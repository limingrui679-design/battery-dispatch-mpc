"""Replay fixed dispatch policies on common late-summer and autumn dates."""

import argparse
import csv
import gzip
import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from comparisons.zone_transfer import TARGET, WEAR
from product.validation.replication.experiment import verify
from storage_dispatch.controller import Grid, dispatch
from storage_dispatch.market import ZONES, calibrate, history, prices
from tools.source import extract, fetch

HERE = Path(__file__).resolve().parent
YEARS = (2024, 2025, 2026)
NAMES = ("bid", *ZONES)
HOURS = HERE / "hours.csv.gz"
LEDGER = HERE / "profit.csv.gz"


def calendar(year):
    """August 1 seeds hourly residuals. August 2–31 warm up the selector."""
    return range(date(year, 8, 1).toordinal(), date(year, 11, 1).toordinal())


def rebuild(cache):
    pins = json.loads((HERE / "sources.json").read_text())
    tasks = [
        (f"{y}{m:02}", key) for y in YEARS for m in (8, 9, 10) for key in ("da", "rt")
    ]
    cache.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as workers:
        if dict(workers.map(lambda t: fetch(t, cache, pins), tasks)) != pins:
            raise ValueError("market archive revision")
    with TemporaryDirectory() as d:
        extract(cache, pins, Path(d), zones=TARGET)
        if (Path(d) / "coverage.json").read_bytes() != (
            HERE / "coverage.json"
        ).read_bytes() or gzip.decompress(
            (Path(d) / HOURS.name).read_bytes()
        ) != gzip.decompress(HOURS.read_bytes()):
            raise ValueError("public extract differs")


def inputs():
    raw = gzip.decompress(HOURS.read_bytes())
    audit = json.loads((HERE / "coverage.json").read_text())
    days = {day for year in YEARS for day in calendar(year)}
    n = len(days) * len(TARGET) * 24
    if (
        audit["uncompressed_sha256"] != hashlib.sha256(raw).hexdigest()
        or audit["excluded_days"]
        or audit["matched_zone_hours"] != n
        or len(raw.splitlines()) != n + 1
    ):
        raise ValueError("incomplete extract")
    data = prices(HOURS)
    if set(data) != set(TARGET) or any(set(d) != days for d in data.values()):
        raise ValueError("unequal coverage")
    return data


def settlements():
    data = inputs()
    grid = Grid()
    fit = calibrate(prices())
    if set(fit) != set(ZONES) or set(fit) & set(data):
        raise ValueError("target used as donor")
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["day", "zone", *NAMES])
    for year in YEARS:
        for t in calendar(year)[1:]:
            for z in TARGET:
                p = data[z]
                da, rt = p[t].T
                lag = history(p, t, lag=2)
                available = np.vstack([p[t - 1][-2:], p[t][:-2]])
                np.testing.assert_array_equal(lag, available[:, 1] - available[:, 0])
                bid = dispatch(
                    grid, da, rt, lag, fit[ZONES[0]], WEAR, "day_ahead", amendment_fee=0
                )
                verify(bid, bid, rt, WEAR)
                profits = [bid.profit]
                for donor in ZONES:
                    plan = dispatch(
                        grid,
                        da,
                        rt,
                        lag,
                        fit[donor],
                        WEAR,
                        "amendment_aware",
                        amendment_fee=1,
                    )
                    verify(plan, bid, rt, WEAR)
                    profits.append(plan.profit)
                if not np.isfinite(profits).all():
                    raise ValueError("invalid settlement")
                w.writerow(
                    [date.fromordinal(t).isoformat(), z, *(f"{v:.7f}" for v in profits)]
                )
    return buf.getvalue().encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.cache:
        rebuild(args.cache)
    result = settlements()
    if args.write:
        LEDGER.write_bytes(gzip.compress(result, mtime=0))
    if gzip.decompress(LEDGER.read_bytes()) != result:
        raise ValueError("daily profits changed")
    print(
        "Verified",
        len(result.splitlines()) - 1,
        "zone-days and all four settlements per day.",
    )
