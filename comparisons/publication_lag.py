"""Settle the same controller under alternative publication delays on identical zone-days."""

import csv
import sys
from datetime import date

import numpy as np
from storage_dispatch.controller import Grid, dispatch
from storage_dispatch.market import calibrate, history, prices, select_days


def month_stratified_dates(dates, repetitions, rng):
    """Draw paired dates within month, preserving the registered calendar allocation."""
    months = np.array([date.fromordinal(day).month for day in dates])
    groups = [np.flatnonzero(months == month) for month in np.unique(months)]
    return np.column_stack(
        [
            rng.choice(group, size=(repetitions, len(group)), replace=True)
            for group in groups
        ]
    )


def measure():
    data = prices()
    fits = calibrate(data)
    dates = select_days(data)
    zones = sorted(data)
    grid = Grid()
    rng = np.random.default_rng(3619)
    # A bootstrap unit carries all zones trading on the same date.
    samples = rng.integers(len(dates), size=(2000, len(dates)))
    stratified = month_stratified_dates(dates, 2000, np.random.default_rng(3619))
    baseline = np.empty((len(dates), len(zones)))
    policies = {lag: np.empty_like(baseline) for lag in (1, 2, 4, 8)}
    for i, day in enumerate(dates):
        for j, zone in enumerate(zones):
            da, rt = data[zone][day].T
            fit = fits[zone]
            baseline[i, j] = dispatch(
                grid, da, rt, history(data[zone], day), fit, 5, "day_ahead"
            ).profit
            for lag, values in policies.items():
                observed = history(data[zone], day, lag)
                values[i, j] = dispatch(
                    grid, da, rt, observed, fit, 5, "feedback", signal_lag=lag
                ).profit
    for lag, profit in policies.items():
        gain = (profit - baseline).mean(axis=1)
        delta = (profit - policies[2]).mean(axis=1)
        lo, hi = np.quantile(delta[samples].mean(axis=1), [0.025, 0.975])
        month_lo, month_hi = np.quantile(delta[stratified].mean(axis=1), [0.025, 0.975])
        yield (
            lag,
            len(dates),
            len(zones),
            *(
                f"{v:.5f}"
                for v in (
                    profit.mean(),
                    gain.mean(),
                    delta.mean(),
                    lo,
                    hi,
                    month_lo,
                    month_hi,
                )
            ),
        )


if __name__ == "__main__":
    w = csv.writer(sys.stdout, lineterminator="\n")
    w.writerow(
        (
            "lag_hours",
            "dates",
            "zones",
            "net_usd_per_day",
            "gain_vs_day_ahead",
            "gain_vs_2h",
            "paired_low",
            "paired_high",
            "month_stratified_low",
            "month_stratified_high",
        )
    )
    w.writerows(measure())
