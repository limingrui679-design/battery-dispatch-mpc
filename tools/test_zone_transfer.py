import csv
import unittest

import numpy as np

from comparisons.zone_transfer import (
    HOURS,
    OUT,
    TARGET,
    WINDOWS,
    ZONES,
    metrics,
    sample_dates,
)
from storage_dispatch.controller import Grid, dispatch
from storage_dispatch.market import calibrate, history, prices


class ZoneTests(unittest.TestCase):
    def test_complete_disjoint_calendar(self):
        self.assertFalse(set(TARGET).intersection(ZONES))
        z = prices(HOURS)
        self.assertEqual(len(z), 8)
        for data in z.values():
            self.assertEqual(len(data), 183)
            for dates in WINDOWS.values():
                self.assertTrue(set(dates).issubset(data))
                self.assertIn(dates.start - 1, data)

    def test_settlement_marks_cannot_choose_actions(self):
        data = prices(HOURS)[TARGET[0]]
        day = WINDOWS["spring"].start
        da, rt = data[day].T
        cal = calibrate(prices())[ZONES[0]]
        lag = history(data, day)

        def path(settlement):
            return dispatch(
                Grid(), da, settlement, lag, cal, 15, "amendment_aware", amendment_fee=1
            ).states

        self.assertEqual(path(rt), path(-rt))

    def test_correlated_zones_do_not_multiply_dates(self):
        rd = sample_dates(14, 7, 44)
        self.assertEqual(rd.shape, (10000, 14))
        self.assertTrue((np.diff(rd[:, :7], axis=1) % 14 == 1).all())
        pair = np.zeros((14, 2, 2))
        pair[0, :, 1] = [20, 8]
        record = metrics(pair, rd)
        self.assertEqual(record["gain"], 1)
        self.assertEqual(record["wins"], 1)
        self.assertEqual(record["leave_one_min"], 0)
        self.assertEqual(record["high"], metrics(np.tile(pair, (1, 4, 1)), rd)["high"])

    def test_zone_average_and_shared_baseline(self):
        with (OUT / "results.csv").open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 2 * 3 * 9)
        for period in WINDOWS:
            matches = [r for r in rows if r["period"] == period]
            for target in (*TARGET, "ALL"):
                self.assertEqual(
                    1, len({r["day_ahead"] for r in matches if r["target"] == target})
                )
            for name in ZONES:
                group = {
                    r["target"]: float(r["gain"]) for r in matches if r["donor"] == name
                }
                self.assertAlmostEqual(
                    group.pop("ALL"), np.mean(list(group.values())), places=5
                )
