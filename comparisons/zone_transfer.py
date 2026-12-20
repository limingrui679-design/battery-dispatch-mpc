"""Move three frozen 2023 calibrations to eight unseen NYISO zones."""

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

from product.validation.replication.experiment import verify
from storage_dispatch.controller import Grid, dispatch
from storage_dispatch.market import ZONES, calibrate, history, prices
from tools.source import extract, fetch

OUT = Path(__file__).with_name("zone-transfer")
TARGET = ("CAPITL", "CENTRL", "DUNWOD", "GENESE", "HUD VL", "MHK VL", "MILLWD", "NORTH")
WINDOWS = {
    "winter": range(date(2025, 12, 1).toordinal(), date(2026, 3, 1).toordinal()),
    "spring": range(date(2026, 4, 1).toordinal(), date(2026, 7, 1).toordinal()),
}
WEAR = 15
HOURS = OUT / "hours.csv.gz"


def rebuild(cache):
    """Verify archive revisions before selecting the two contiguous blocks."""
    pins = json.loads((OUT / "sources.json").read_text())
    tasks = [
        (f"{y}{m:02}", side)
        for y, months in ((2025, (11, 12)), (2026, range(1, 7)))
        for m in months
        for side in ("da", "rt")
    ]
    cache.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        if dict(pool.map(lambda task: fetch(task, cache, pins), tasks)) != pins:
            raise ValueError("market archive revision")
    days = {
        date.fromordinal(i).isoformat()
        for r in WINDOWS.values()
        for i in range(r.start - 1, r.stop)
    }
    with TemporaryDirectory() as t:
        extract(cache, pins, Path(t), zones=TARGET)
        with gzip.open(Path(t) / HOURS.name, "rb") as f:
            selected = [next(f)] + [r for r in f if r[:10].decode() in days]
    if len(selected) != 1 + len(days) * len(TARGET) * 24:
        raise ValueError("missing hour or duplicate market timestamp")
    return b"".join(selected)


def sample_dates(n, length, seed):
    """Use the same circular blocks for every zone and donor on a calendar."""
    if not 1 <= length <= n:
        raise ValueError("block exceeds sample")
    starts = np.random.default_rng(seed).integers(
        n, size=(10000, (n + length - 1) // length)
    )
    return ((starts[:, :, None] + np.arange(length)) % n).reshape(10000, -1)[:, :n]


def metrics(paired, draws):
    # [date, zone, policy]. Average zones first to preserve shared shocks.
    dates = paired.mean(axis=1)
    edge = dates[:, 1] - dates[:, 0]
    low, high = np.quantile(edge[draws].mean(axis=1), [0.025, 0.975])
    drop = (edge.sum() - edge) / (len(edge) - 1)
    return {
        "days": len(edge),
        "zones": paired.shape[1],
        "day_ahead": dates[:, 0].mean(),
        "feedback": dates[:, 1].mean(),
        "gain": edge.mean(),
        "low": low,
        "high": high,
        "leave_one_min": drop.min(),
        "leave_one_max": drop.max(),
        "wins": int(sum(edge > 1e-8)),
        "losses": int(sum(edge < -1e-8)),
    }


def replay():
    market = prices(HOURS)
    required = {i for r in WINDOWS.values() for i in range(r.start - 1, r.stop)}
    if set(market) != set(TARGET) or any(set(v) != required for v in market.values()):
        raise ValueError("target zone calendar")
    donors = calibrate(prices())
    if set(donors) != set(ZONES) or set(donors) & set(TARGET):
        raise ValueError("training overlap")
    grid = Grid()
    for season, days in WINDOWS.items():
        draws = sample_dates(len(days), 7, 8001)
        values = np.empty((len(ZONES), len(days), len(TARGET), 2))
        for j, day in enumerate(days):
            for k, name in enumerate(TARGET):
                panel = market[name]
                da, rt = panel[day].T
                lagged = history(panel, day, lag=2)
                expected = np.vstack([panel[day - 1][-2:], panel[day][:-2]])
                np.testing.assert_array_equal(lagged, expected[:, 1] - expected[:, 0])
                fixed = dispatch(
                    grid,
                    da,
                    rt,
                    lagged,
                    donors[ZONES[0]],
                    WEAR,
                    "day_ahead",
                    amendment_fee=0,
                )
                verify(fixed, fixed, rt, WEAR)
                for i, source in enumerate(ZONES):
                    control = dispatch(
                        grid,
                        da,
                        rt,
                        lagged,
                        donors[source],
                        WEAR,
                        "amendment_aware",
                        amendment_fee=1,
                    )
                    verify(control, fixed, rt, WEAR)
                    values[i, j, k] = fixed.profit, control.profit
        for i, donor in enumerate(ZONES):
            for z, target in enumerate((*TARGET, "ALL")):
                pair = values[i] if target == "ALL" else values[i, :, z : z + 1]
                yield dict(
                    period=season, donor=donor, target=target, **metrics(pair, draws)
                )


def report():
    buf = io.StringIO()
    for num, row in enumerate(replay()):
        if num == 0:
            writer = csv.DictWriter(buf, fieldnames=row.keys(), lineterminator="\n")
            writer.writeheader()
        writer.writerow(
            {k: f"{v:.6f}" if isinstance(v, np.floating) else v for k, v in row.items()}
        )
    return buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cache", type=Path, help="rebuild the extract from pinned NYISO ZIPs"
    )
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.cache:
        raw = rebuild(args.cache)
        if args.write:
            HOURS.write_bytes(gzip.compress(raw, mtime=0))
        elif gzip.decompress(HOURS.read_bytes()) != raw:
            raise ValueError("source reconstruction mismatch")
    digest = hashlib.sha256(gzip.decompress(HOURS.read_bytes())).hexdigest()
    index, out = OUT / "hours.sha256", OUT / "results.csv"
    if args.write:
        index.write_text(digest + "\n")
    if digest != index.read_text().strip():
        raise ValueError("hourly extract changed")
    text = report()
    if args.write:
        out.write_text(text)
    if out.read_text() != text:
        raise ValueError("zone comparison changed")
    print("Reconciled 1,448 paired zone-days and 5,792 dispatch paths.")


if __name__ == "__main__":
    main()
