"""Absolute cash flows, tie handling and information timing for nomination fees."""

import csv
import gzip
import itertools
import unittest
from pathlib import Path

import numpy as np

from storage_dispatch.controller import Grid, dispatch, residual_forecast
from storage_dispatch.market import calibrate, history, prices


def scalar_move(current, nxt, steps, price, wear, nomination, fee):
    delta = (nxt - current) / steps
    flow = -delta / 0.95 if delta > 0 else -delta * 0.95
    if abs(flow) > 0.25 + 1e-12:
        return -np.inf
    return price * flow - wear * abs(delta) - fee * (nxt - current != nomination)


def scalar_first(prices, wear, plan, fee):
    # Follow each feasible successor separately. Lower successor breaks exact ties.
    count = 41
    remaining = np.full(count, -np.inf)
    remaining[20] = 0
    states = np.arange(count)
    delta = (states[None, :] - states[:, None]) / 40
    flow = np.where(delta > 0, -delta / 0.95, -0.95 * delta)
    possible = [np.flatnonzero(abs(row) <= 0.25 + 1e-12) for row in flow]
    for price, nominated in reversed(list(zip(prices, plan))):
        values, choices = [], []
        for s, options in enumerate(possible):
            reward = price * flow[s, options] - wear * abs(delta[s, options])
            value = reward - fee * ((options - s) != nominated) + remaining[options]
            best = max(value)
            values.append(best)
            choices.append(
                options[next((i for i, v in enumerate(value) if v >= best - 1e-10), 0)]
            )
        remaining = np.array(values)
    return choices


class AmendmentTests(unittest.TestCase):
    def test_finite_horizon_against_exhaustive_paths(self):
        grid = Grid(10)
        price = [-22.5, 67, 8]
        nomination = [-1, 2, -1]
        for fee in (0, 0.25, 10):
            choices, values = grid.solve(
                price, 5, nomination=nomination, amendment_fee=fee
            )
            for start in range(11):
                feasible = []
                for middle in itertools.product(range(11), repeat=2):
                    path = (start, *middle, 5)
                    cash = sum(
                        scalar_move(
                            path[i], path[i + 1], 10, price[i], 5, nomination[i], fee
                        )
                        for i in range(3)
                    )
                    if np.isfinite(cash):
                        feasible.append((cash, path[1]))
                if feasible:
                    optimum = max(v for v, _ in feasible)
                    self.assertAlmostEqual(values[start], optimum)
                    self.assertEqual(
                        choices[start],
                        min(n for v, n in feasible if v >= optimum - 1e-10),
                    )
                else:
                    self.assertFalse(np.isfinite(values[start]))

    def test_invalid_and_missing_nomination(self):
        grid = Grid()
        for plan, fee in (
            ([1], -1),
            ([0.1], 1),
            ([], 1),
            (None, 1),
            ([1], float("nan")),
        ):
            with self.assertRaises(ValueError):
                grid.solve([3], 5, nomination=plan, amendment_fee=fee)

    @classmethod
    def setUpClass(cls):
        cls.data = prices()
        cls.cal = calibrate(cls.data)

    def test_action_timing_and_extreme_fee(self):
        zone = "LONGIL"
        day = max(self.data[zone])
        da, rt = self.data[zone][day].T
        lagged = history(self.data[zone], day)
        grid = Grid()
        args = (grid, da, rt, lagged, self.cal[zone], 5)
        fixed = dispatch(*args, "day_ahead", amendment_fee=0)
        self.assertEqual(
            dispatch(*args, "amendment_aware", amendment_fee=10000).states, fixed.states
        )
        perturbed = {day: self.data[zone][day].copy()}
        if day - 1 in self.data[zone]:
            perturbed[day - 1] = self.data[zone][day - 1]
        perturbed[day][8:, 1] += 500
        original = dispatch(*args, "amendment_aware", amendment_fee=1)
        changed = dispatch(
            grid,
            da,
            perturbed[day][:, 1],
            history(perturbed, day),
            self.cal[zone],
            5,
            "amendment_aware",
            amendment_fee=1,
        )
        # Hour 8 settlement first enters the signal for hour 10.
        self.assertEqual(original.states[:11], changed.states[:11])

    def test_independent_historical_first_actions(self):
        from datetime import date

        observed = {}
        path = (
            Path(__file__).resolve().parents[1]
            / "comparisons/amendment-zone-days.csv.gz"
        )
        with gzip.open(path, "rt") as stream:
            for row in csv.DictReader(stream):
                panel = row["panel"]
                if panel not in observed:
                    observed[panel] = (row["date"], {})
                first_date, schedules = observed[panel]
                if row["date"] == first_date and float(row["fee"]) == 1:
                    schedules[row["zone"], row["policy"]] = list(
                        map(int, row["states"].split(":"))
                    )
        for day, schedules in observed.values():
            ordinal = date.fromisoformat(day).toordinal()
            for zone, fit in self.cal.items():
                da, _ = self.data[zone][ordinal].T
                latest = history(self.data[zone], ordinal)
                plan = np.diff(schedules[zone, "day_ahead"])
                states = schedules[zone, "amendment_aware"]
                for h in (0, 8, 16):
                    forecast = residual_forecast(da, h, latest[h], fit)
                    choices = scalar_first(forecast, 5, plan[h:], 1)
                    self.assertEqual(choices[states[h]], states[h + 1])
