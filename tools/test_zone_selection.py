import unittest

import numpy as np

from comparisons.zone_selection.audit import choose, read, selected
from comparisons.zone_selection.influence import diagnostics
from comparisons.zone_selection.market import NAMES, TARGET, YEARS, inputs


class SelectionTest(unittest.TestCase):
    def test_cutoff_and_ties(self):
        values = np.zeros((42, 3, 4), dtype=np.int64)
        values[0, :, 1] = 500
        values[29:, :, 2] = 1000
        with self.assertRaises(ValueError):
            choose(values, 28)
        for shared in (True, False):
            np.testing.assert_array_equal(choose(values, 30, shared), [0, 0, 0])
        values[1, 0, 1] = 9
        values[28, 1, 2] = 8
        np.testing.assert_array_equal(choose(values, 30), [1, 2, 0])
        np.testing.assert_array_equal(choose(values, 30, True), [1, 1, 1])

    def test_each_prediction_can_be_reproduced_from_a_prefix(self):
        self.assertEqual(set(inputs()), set(TARGET))
        panels = dict(read())
        self.assertEqual(set(YEARS), set(panels))
        for data in panels.values():
            picks = selected(data)
            self.assertEqual(data.shape, (91, 8, 4))
            self.assertEqual(picks.shape, (61, 8, 6))
            for i in range(61):
                prev = data[i + 1 : i + 29].sum(axis=0)
                np.testing.assert_array_equal(picks[i, :, -2], prev.argmax(axis=1))
                np.testing.assert_array_equal(
                    picks[i, :, -1], prev.sum(axis=0).argmax()
                )
                for j in range(len(NAMES)):
                    self.assertTrue((picks[i, :, j] == j).all())

    def test_removing_information_can_change_later_decisions(self):
        L = np.zeros((91, 8, 4), dtype=np.int64)
        L[30, :, 1] = 20000000
        L[32, :, 1] = -10000000
        first = next(diagnostics(2026, L))
        self.assertEqual(first["omit_score"], -1 / 60)
        self.assertEqual(first["omit_score_and_history"], 0)
        self.assertEqual(first["later_choices_changed"], 28 * 8)
