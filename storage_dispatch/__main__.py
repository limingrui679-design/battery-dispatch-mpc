"""Print the information available and battery decision at each hour of one zone-day."""

import argparse
from datetime import date

import numpy as np

from .controller import OPERATING_POLICIES, Grid, dispatch
from .market import ZONES, calibrate, history, prices


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", required=True, type=date.fromisoformat)
    parser.add_argument("--zone", choices=ZONES, default="N.Y.C.")
    parser.add_argument("--policy", choices=OPERATING_POLICIES, default="feedback")
    parser.add_argument("--wear", type=float, default=5)
    parser.add_argument(
        "--amendment-fee",
        type=float,
        help="modeled dollars per hour departing from the day-ahead instruction",
    )
    a = parser.parse_args()
    if a.amendment_fee is not None and (
        not np.isfinite(a.amendment_fee) or a.amendment_fee < 0
    ):
        parser.error("amendment fee must be finite and nonnegative")
    data = prices()
    cal = calibrate(data)[a.zone]
    date_key = a.date.toordinal()
    if a.date.year != 2024 or date_key not in data[a.zone]:
        parser.error("choose a complete 2024 date")
    da, rt = data[a.zone][date_key].T
    lag = history(data[a.zone], date_key)
    grid = Grid()
    x = dispatch(
        grid, da, rt, lag, cal, a.wear, a.policy, amendment_fee=a.amendment_fee
    )
    print(
        "hour  day-ahead   latest_error(t-2)  signal   soc_start  soc_end  realized_RT"
    )
    for h in range(24):
        eligible = f"{lag[h]:8.2f}" if np.isfinite(lag[h]) else " missing"
        print(
            f"{h:02}    {da[h]:8.2f}   {eligible}      {x.signals[h]:8.2f}    {x.states[h] / grid.steps:.3f}      {x.states[h + 1] / grid.steps:.3f}    {rt[h]:8.2f}"
        )
    if x.amended_hours is not None:
        print(
            f"Amended hours {x.amended_hours} of 24 · modeled amendment cost ${x.amendment_cost:.2f}"
        )
    print(
        f"Modeled net dollars {x.profit:.2f} · cell-side throughput {x.throughput:.3f} MWh"
    )


if __name__ == "__main__":
    main()
