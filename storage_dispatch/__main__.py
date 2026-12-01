"""Print the information available and battery decision at each hour of one zone-day."""

import argparse
from datetime import date

import numpy as np

from .controller import POLICIES, Grid, dispatch
from .market import ZONES, calibrate, history, prices


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", required=True, type=date.fromisoformat)
    parser.add_argument("--zone", choices=ZONES, default="N.Y.C.")
    parser.add_argument("--policy", choices=POLICIES, default="feedback")
    parser.add_argument("--wear", type=float, default=5)
    a = parser.parse_args()
    data = prices()
    cal = calibrate(data)[a.zone]
    date_key = a.date.toordinal()
    if a.date.year != 2024 or date_key not in data[a.zone]:
        parser.error("choose a complete 2024 date")
    da, rt = data[a.zone][date_key].T
    lag = history(data[a.zone], date_key)
    grid = Grid()
    x = dispatch(grid, da, rt, lag, cal, a.wear, a.policy)
    print(
        "hour  day-ahead   latest_error(t-2)  signal   soc_start  soc_end  realized_RT"
    )
    for h in range(24):
        eligible = f"{lag[h]:8.2f}" if np.isfinite(lag[h]) else " missing"
        print(
            f"{h:02}    {da[h]:8.2f}   {eligible}      {x.signals[h]:8.2f}    {x.states[h] / grid.steps:.3f}      {x.states[h + 1] / grid.steps:.3f}    {rt[h]:8.2f}"
        )
    print(
        f"Modeled net dollars {x.profit:.2f} · cell-side throughput {x.throughput:.3f} MWh"
    )


if __name__ == "__main__":
    main()
