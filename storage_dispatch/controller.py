"""Finite-state dynamic programming with a hard terminal charge and signed grid flow."""

from dataclasses import dataclass

import numpy as np

ETA = 0.95
POWER = 0.25
WEARS = (0.0, 5.0, 15.0, 30.0)
POLICIES = ("threshold", "day_ahead", "open_replan", "feedback", "hindsight")


OPERATING_POLICIES = (*POLICIES, "amendment_aware")


class Grid:
    def __init__(self, steps=40):
        if not isinstance(steps, int) or steps < 2 or steps % 2:
            raise ValueError("positive even number of energy intervals required")
        self.steps = steps
        levels = np.arange(steps + 1)
        self.movements = levels[None, :] - levels[:, None]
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

    def solve(self, forecast, wear, *, full=False, nomination=None, amendment_fee=0.0):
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
        if not np.isfinite(amendment_fee) or amendment_fee < 0:
            raise ValueError("amendment fee must be finite and nonnegative")
        if nomination is not None:
            nomination = np.asarray(nomination)
            if nomination.shape != forecast.shape or not np.issubdtype(
                nomination.dtype, np.integer
            ):
                raise ValueError(
                    "nomination must give one integer grid movement per price"
                )
        elif amendment_fee:
            raise ValueError("a priced plan requires a nomination")
        future = self.terminal.copy()
        penalty = np.where(self.valid, -wear * self.throughput, -np.inf)
        actions = [] if full else None
        for h in reversed(range(len(forecast))):
            values = forecast[h] * self.flow + penalty + future[None, :]
            if amendment_fee:
                values -= amendment_fee * (self.movements != nomination[h])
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
    amended_hours: int | None = None
    amendment_cost: float = 0.0


def dispatch(
    grid,
    day_ahead,
    realised,
    lagged,
    cal,
    wear,
    policy,
    *,
    signal_lag=2,
    amendment_fee=None,
):
    if (
        policy not in OPERATING_POLICIES
        or len(day_ahead) != 24
        or len(realised) != 24
        or len(lagged) != 24
        or wear < 0
    ):
        raise ValueError("invalid operating scenario")
    if amendment_fee is not None and (
        not np.isfinite(amendment_fee) or amendment_fee < 0
    ):
        raise ValueError("amendment fee must be finite and nonnegative")
    nomination = None
    if amendment_fee is not None or policy == "amendment_aware":
        nomination_matrix, _ = grid.solve(day_ahead, wear, full=True)
        nominated_state = grid.target
        nomination = []
        for action_row in nomination_matrix:
            nxt = int(action_row[nominated_state])
            nomination.append(nxt - nominated_state)
            nominated_state = nxt
        nomination = np.asarray(nomination)
    fee = float(amendment_fee or 0.0)
    matrix = None
    if policy in ("day_ahead", "hindsight"):
        matrix, _ = grid.solve(
            realised if policy == "hindsight" else day_ahead,
            wear,
            full=True,
            nomination=nomination,
            amendment_fee=fee if policy == "hindsight" else 0.0,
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
                if policy in ("feedback", "amendment_aware")
                else day_ahead[h:]
            )
            signal = prices[0]
            if policy == "amendment_aware" and fee:
                actions, _ = grid.solve(
                    prices, wear, nomination=nomination[h:], amendment_fee=fee
                )
            else:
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
    amended = (
        None
        if nomination is None
        else int(np.count_nonzero(np.diff(states) != nomination))
    )
    amendment_cost = fee * (amended or 0)
    return Result(
        states,
        signals,
        gross - wear * throughput - amendment_cost,
        gross,
        throughput,
        float(-np.minimum(flows, 0).sum()),
        float(np.maximum(flows, 0).sum()),
        amended,
        amendment_cost,
    )
