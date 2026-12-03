"""Finite-state dynamic programming with a hard terminal charge and signed grid flow."""

from dataclasses import dataclass

import numpy as np

ETA = 0.95
POWER = 0.25
WEARS = (0.0, 5.0, 15.0, 30.0)
POLICIES = ("threshold", "day_ahead", "open_replan", "feedback", "hindsight")


class Grid:
    def __init__(self, steps=40):
        if not isinstance(steps, int) or steps < 2 or steps % 2:
            raise ValueError("positive even number of energy intervals required")
        self.steps = steps
        self.target = steps // 2
        soc = np.arange(steps + 1) / steps
        delta = soc[None, :] - soc[:, None]
        self.flow = np.where(delta > 0, -delta / ETA, -delta * ETA)
        self.throughput = np.abs(delta)
        self.valid = np.abs(self.flow) <= POWER + 1e-12
        self.terminal = np.full(steps + 1, -np.inf)
        self.terminal[self.target] = 0.0
        self.can_finish = np.zeros((25, steps + 1), dtype=bool)
        self.can_finish[0, self.target] = True
        for i in range(1, 25):
            self.can_finish[i] = np.any(
                self.valid & self.can_finish[i - 1][None, :], axis=1
            )

    def solve(self, forecast, wear, *, full=False):
        forecast = np.asarray(forecast, dtype=float)
        if (
            forecast.ndim != 1
            or not len(forecast)
            or not np.isfinite(forecast).all()
            or not np.isfinite(wear)
            or wear < 0
        ):
            raise ValueError(
                "expected a finite one-dimensional price path and a nonnegative wear charge"
            )
        future = self.terminal.copy()
        penalty = np.where(self.valid, -wear * self.throughput, -np.inf)
        actions = [] if full else None
        for price in forecast[::-1]:
            values = price * self.flow + penalty + future[None, :]
            future = np.max(values, axis=1)
            if full:
                actions.append(
                    np.argmax(
                        np.isfinite(values) & (values >= future[:, None] - 1e-10),
                        axis=1,
                    )
                )
        if full:
            return np.array(actions[::-1]), future
        return np.argmax(
            np.isfinite(values) & (values >= future[:, None] - 1e-10), axis=1
        ), future

    def threshold(self, state, h, price, wear, cal):
        options = np.flatnonzero(self.valid[state] & self.can_finish[23 - h])
        if price < cal.low_price - wear:
            return int(options[-1])
        if price > cal.high_price + wear:
            return int(options[0])
        return min(
            map(int, options), key=lambda j: (abs(j - state), abs(j - self.target), j)
        )


def residual_forecast(day_ahead, h, latest, cal, lag=2):
    if type(lag) is not int or not 1 <= lag <= 24:
        raise ValueError("publication lag must be 1 to 24 hours")
    forecast = day_ahead[h:].copy()
    if np.isfinite(latest):
        clipped = np.clip(latest, cal.clip_low, cal.clip_high)
        forecast += clipped * np.power(cal.rho, np.arange(lag, lag + len(forecast)))
    return forecast


@dataclass
class Result:
    states: list
    signals: list
    profit: float
    gross: float
    throughput: float
    imports: float
    exports: float


def dispatch(grid, day_ahead, realised, lagged, cal, wear, policy, *, signal_lag=2):
    if (
        policy not in POLICIES
        or len(day_ahead) != 24
        or len(realised) != 24
        or len(lagged) != 24
        or wear < 0
    ):
        raise ValueError("invalid operating scenario")
    matrix = None
    if policy in ("day_ahead", "hindsight"):
        matrix, _ = grid.solve(
            realised if policy == "hindsight" else day_ahead, wear, full=True
        )
    state = grid.target
    states = [state]
    signals = []
    flows = []
    turnovers = []
    for h in range(24):
        signal = day_ahead[h]
        if policy == "threshold":
            nxt = grid.threshold(state, h, signal, wear, cal)
        elif matrix is not None:
            nxt = int(matrix[h, state])
            if policy == "hindsight":
                signal = realised[h]
        else:
            prices = (
                residual_forecast(day_ahead, h, lagged[h], cal, signal_lag)
                if policy == "feedback"
                else day_ahead[h:]
            )
            signal = prices[0]
            actions, _ = grid.solve(prices, wear)
            nxt = int(actions[state])
        if not grid.valid[state, nxt] or not grid.can_finish[23 - h, nxt]:
            raise ValueError("infeasible dispatch")
        signals.append(float(signal))
        flows.append(grid.flow[state, nxt])
        turnovers.append(grid.throughput[state, nxt])
        states.append(nxt)
        state = nxt
    if state != grid.target:
        raise AssertionError("terminal inventory")
    gross = float(np.dot(realised, flows))
    throughput = float(np.sum(turnovers))
    return Result(
        states,
        signals,
        gross - wear * throughput,
        gross,
        throughput,
        float(-np.minimum(flows, 0).sum()),
        float(np.maximum(flows, 0).sum()),
    )
