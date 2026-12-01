"""Compare dynamic programming with HiGHS integer optimization on market price paths."""

from datetime import date

import pandas as pd

from storage_dispatch.controller import Grid
from storage_dispatch.market import prices, select_days
from tools.audit import integer_reference


def measure():
    prices_by_zone = prices()
    selected = select_days(prices_by_zone)[::12]
    table = pd.read_csv("results/daily.csv").query("intervals==40")
    grid = Grid(40)
    rows = []
    for zone, series in sorted(prices_by_zone.items()):
        for ordinal in selected:
            day = date.fromordinal(ordinal).isoformat()
            for wear in (5, 30):
                path = series[ordinal][:, 1]
                _, values = grid.solve(path, wear)
                native = float(values[grid.target])
                reference = integer_reference(path, wear, 40)
                if abs(native - reference) > 1e-6:
                    raise ValueError((day, zone, wear, native, reference))
                policies = (
                    table[
                        (table.zone == zone)
                        & (table.date == day)
                        & (table.wear == wear)
                    ]
                    .set_index("policy")
                    .net
                )
                rows.append(
                    [
                        day,
                        zone,
                        wear,
                        round(native, 6),
                        round(reference, 6),
                        round(reference - policies["feedback"], 6),
                        round(policies["feedback"] - policies["day_ahead"], 6),
                    ]
                )
    return [
        "day",
        "zone",
        "wear_dollars",
        "dp_oracle_usd",
        "highs_oracle_usd",
        "remaining_oracle_gap_usd",
        "feedback_gain_usd",
    ], rows


if __name__ == "__main__":
    import csv
    import sys

    columns, records = measure()
    output = csv.writer(sys.stdout, lineterminator="\n")
    output.writerow(columns)
    output.writerows(records)
