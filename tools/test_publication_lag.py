import unittest
from datetime import date
from comparisons.publication_lag import month_stratified_dates
import numpy as np
from storage_dispatch.controller import residual_forecast
from storage_dispatch.market import Calibration, history


class PublicationLag(unittest.TestCase):
    def test_signal_uses_only_eligible_hours(self):
        data = {
            80: np.column_stack((np.zeros(24), np.arange(24))),
            81: np.column_stack((np.zeros(24), np.arange(24, 48))),
        }
        for lag in (1, 2, 4, 8, 24):
            np.testing.assert_equal(
                history(data, 81, lag), np.arange(24 - lag, 48 - lag)
            )
            missing = history({81: data[81]}, 81, lag)
            self.assertTrue(np.isnan(missing[:lag]).all())
            np.testing.assert_equal(missing[lag:], np.arange(24, 48 - lag))

    def test_every_draw_preserves_each_months_held_out_date_count(self):
        dates = [date(2024, m, day).toordinal() for m, day in [(2, 1), (1, 1), (2, 4)]]
        draws = month_stratified_dates(dates, 25, np.random.default_rng(21))
        months = np.array([date.fromordinal(d).month for d in dates])
        for sample in draws:
            self.assertEqual(sorted(months[sample]), [1, 2, 2])

    def test_age_changes_ar_exponent(self):
        cal = Calibration(0.5, -100, 100, 0, 1, 0, 1)
        np.testing.assert_allclose(
            residual_forecast(np.array([0.0, 0.0, 0.0]), 1, 8.0, cal, 3), [1, 0.5]
        )
