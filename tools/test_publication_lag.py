import unittest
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

    def test_age_changes_ar_exponent(self):
        cal = Calibration(0.5, -100, 100, 0, 1, 0, 1)
        np.testing.assert_allclose(
            residual_forecast(np.array([0.0, 0.0, 0.0]), 1, 8.0, cal, 3), [1, 0.5]
        )
