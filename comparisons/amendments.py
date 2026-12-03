"""Replay historical prices under alternative costs of changing hourly instructions."""

import argparse
import csv
import gzip
import io
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np

from comparisons.publication_lag import month_stratified_dates
from storage_dispatch.controller import Grid, dispatch
from storage_dispatch.market import calibrate, history, prices, select_days

OUT = Path(__file__).resolve().parent
FEES = (0.0, 0.25, 1.0, 2.0)
POLICIES = ("day_ahead", "feedback", "amendment_aware")
COLUMNS = (
    "panel",
    "date",
    "zone",
    "fee",
    "policy",
    "net_usd",
    "gross_usd",
    "throughput_mwh",
    "amended_hours",
    "states",
)
METRICS = ("gain", "ci_low", "ci_high", "wins", "ties", "losses")
SUMMARY = (
    "panel",
    "fee",
    "policy",
    "dates",
    "zone_days",
    "mean_net_usd",
    "mean_amended_hours",
    "feedback_break_even_fee",
) + tuple(f"{base}_{metric}" for base in POLICIES[:2] for metric in METRICS)


def setup_worker():
    global records, calibration, grid
    records = prices()
    calibration = calibrate(records)
    grid = Grid()


def settle_day(task):
    panel, ordinal = task
    day = date.fromordinal(ordinal).isoformat()
    rows = []
    for zone in sorted(records):
        da, rt = records[zone][ordinal].T
        args = (grid, da, rt, history(records[zone], ordinal), calibration[zone], 5)
        fixed = dispatch(*args, "day_ahead", amendment_fee=0)
        ordinary = dispatch(*args, "feedback", amendment_fee=0)
        for fee in FEES:
            aware = (
                dispatch(*args, "amendment_aware", amendment_fee=fee)
                if fee
                else ordinary
            )
            for policy, run in zip(POLICIES, (fixed, ordinary, aware)):
                net = run.gross - 5 * run.throughput - fee * run.amended_hours
                rows.append(
                    (
                        panel,
                        day,
                        zone,
                        fee,
                        policy,
                        f"{net:.10f}",
                        f"{run.gross:.10f}",
                        f"{run.throughput:.10f}",
                        run.amended_hours,
                        ":".join(map(str, run.states)),
                    )
                )
    return rows


def collect(workers):
    data = prices()
    reference = set(select_days(data))
    common = sorted(set.intersection(*(set(days) for days in data.values())))
    tasks = [
        ("reference96" if d in reference else "followup", d)
        for d in common
        if date.fromordinal(d).year == 2024
    ]
    if workers == 1:
        setup_worker()
        return [r for t in tasks for r in settle_day(t)]
    with ProcessPoolExecutor(max_workers=workers, initializer=setup_worker) as pool:
        return [r for batch in pool.map(settle_day, tasks, chunksize=3) for r in batch]


def summarize(rows):
    # Each key must contain one return for every zone on every included date.
    lookup = {
        (panel, day, zone, fee, policy): (float(net), amended)
        for panel, day, zone, fee, policy, net, _, _, amended, _ in rows
    }
    zones = sorted({r[2] for r in rows})
    for panel in ("followup", "reference96"):
        dates = sorted({r[1] for r in rows if r[0] == panel})
        samples = month_stratified_dates(
            [date.fromisoformat(day).toordinal() for day in dates],
            2000,
            np.random.default_rng(4261),
        )

        def values(fee, policy, panel=panel, dates=dates):
            return np.array(
                [
                    [lookup[panel, day, zone, fee, policy] for zone in zones]
                    for day in dates
                ]
            )

        fixed = values(0, "day_ahead")
        ordinary = values(0, "feedback")
        break_even = (ordinary[:, :, 0] - fixed[:, :, 0]).sum() / ordinary[
            :, :, 1
        ].sum()
        for fee in FEES:
            baselines = [values(fee, p)[:, :, 0] for p in POLICIES[:2]]
            for policy in POLICIES:
                net, counts = np.moveaxis(values(fee, policy), 2, 0)
                row = [
                    panel,
                    fee,
                    policy,
                    len(dates),
                    net.size,
                    f"{net.mean():.6f}",
                    f"{counts.mean():.6f}",
                    f"{break_even:.6f}" if policy == "feedback" else "",
                ]
                for base in baselines:
                    differences = (net - base).mean(axis=1)
                    lo, hi = np.quantile(
                        differences[samples].mean(axis=1), [0.025, 0.975]
                    )
                    row.extend(
                        (
                            f"{differences.mean():.6f}",
                            f"{lo:.6f}",
                            f"{hi:.6f}",
                            int((differences > 1e-8).sum()),
                            int((np.abs(differences) <= 1e-8).sum()),
                            int((differences < -1e-8).sum()),
                        )
                    )
                yield row


def as_csv(header, rows):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return buf.getvalue().encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="replace archived experiment results"
    )
    parser.add_argument("--workers", type=int, choices=range(1, 17), default=2)
    opt = parser.parse_args()
    rows = collect(opt.workers)
    for name, content in (
        ("amendment-zone-days.csv.gz", as_csv(COLUMNS, rows)),
        ("amendment-summary.csv", as_csv(SUMMARY, summarize(rows))),
    ):
        path = OUT / name
        if opt.write:
            if path.suffix == ".gz":
                with (
                    path.open("wb") as raw,
                    gzip.GzipFile(
                        filename="", fileobj=raw, mode="wb", mtime=0
                    ) as stream,
                ):
                    stream.write(content)
            else:
                path.write_bytes(content)
        else:
            saved = path.read_bytes()
            if (gzip.decompress(saved) if path.suffix == ".gz" else saved) != content:
                raise SystemExit(f"archived comparison differs: {name}")
    print(f"Verified {len(rows):,} zone-day/policy/fee settlements.")


if __name__ == "__main__":
    main()
