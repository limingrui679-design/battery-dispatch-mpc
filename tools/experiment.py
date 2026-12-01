"""Replay the locked date panel and two independent discretization sensitivities."""

import argparse
import csv
import gzip
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from datetime import date
from pathlib import Path

import numpy as np

from storage_dispatch.controller import POLICIES, WEARS, Grid, dispatch
from storage_dispatch.market import ROOT, ZONES, calibrate, history, prices, select_days

_DATA = None
_FITS = None
_GRIDS = {}


def initialize(data_path):
    global _DATA, _FITS, _GRIDS
    _DATA = prices(data_path)
    _FITS = calibrate(_DATA)
    _GRIDS = {}


def run_block(case):
    zone, ordinal, steps = case
    if steps not in _GRIDS:
        _GRIDS[steps] = Grid(steps)
    grid = _GRIDS[steps]
    fit = _FITS[zone]
    da, rt = _DATA[zone][ordinal].T
    past = history(_DATA[zone], ordinal)
    rmse = float(np.sqrt(np.mean((rt - da) ** 2)))
    band = (
        "low" if rmse <= fit.rmse_low else "medium" if rmse <= fit.rmse_high else "high"
    )
    day = date.fromordinal(ordinal).isoformat()
    output = []
    for wear in WEARS if steps == 40 else (5.0,):
        for policy in POLICIES:
            x = dispatch(grid, da, rt, past, fit, wear, policy)
            ident = {
                "date": day,
                "zone": zone,
                "intervals": steps,
                "wear": int(wear),
                "policy": policy,
            }
            stats = {
                **ident,
                "error_band": band,
                "rmse": round(rmse, 8),
                "gross": round(x.gross, 8),
                "throughput": round(x.throughput, 8),
                "net": round(x.profit, 8),
                "import_mwh": round(x.imports, 8),
                "export_mwh": round(x.exports, 8),
            }
            trajectory = {
                **ident,
                "state_ticks": x.states,
                "forecast": [round(y, 9) for y in x.signals],
            }
            output.append((stats, trajectory))
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "results")
    p.add_argument("--data", type=Path, default=ROOT / "data/hours.csv.gz")
    p.add_argument("--workers", type=int, default=3)
    a = p.parse_args()
    records = prices(a.data)
    fits = calibrate(records)
    dates = select_days(records)
    fine_dates = {
        min(k for k in dates if date.fromordinal(k).month == m) for m in range(1, 13)
    }
    jobs = [
        (zone, k, steps)
        for k in dates
        for zone in ZONES
        for steps in ((40, 20, 80) if k in fine_dates else (40,))
    ]
    a.out.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(
        max_workers=a.workers, initializer=initialize, initargs=(a.data,)
    ) as pool:
        daily = []
        paths = []
        for block in pool.map(run_block, jobs, chunksize=2):
            for row, trajectory in block:
                daily.append(row)
                paths.append(
                    json.dumps(trajectory, separators=(",", ":"), allow_nan=False)
                )
    with (a.out / "daily.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=daily[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(daily)
    raw = ("\n".join(paths) + "\n").encode()
    with (
        (a.out / "actions.jsonl.gz").open("wb") as f,
        gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0) as compressed,
    ):
        compressed.write(raw)
    meta = {
        "calibration": {
            z: {k: round(v, 9) for k, v in asdict(c).items()}
            for z, c in sorted(fits.items())
        },
        "dates": [str(date.fromordinal(k)) for k in dates],
        "grid_sensitivity_dates": [
            str(date.fromordinal(k)) for k in sorted(fine_dates)
        ],
        "primary_policy_days": sum(row["intervals"] == 40 for row in daily),
        "sensitivity_policy_days": sum(row["intervals"] != 40 for row in daily),
        "hourly_actions": 24 * len(daily),
    }
    (a.out / "design.json").write_text(
        json.dumps(meta, sort_keys=True, indent=2) + "\n"
    )
    print(
        f"{len(dates)} dates, {len(daily)} policy-days, {24 * len(daily):,} settled hourly actions"
    )


if __name__ == "__main__":
    main()
