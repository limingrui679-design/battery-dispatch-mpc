"""Choose the dispatch rule for D using only complete settlements through D-2."""

import argparse
import csv
import gzip
import io
from datetime import date

import numpy as np

from comparisons.zone_selection.market import (
    HERE,
    LEDGER,
    NAMES,
    TARGET,
    YEARS,
    calendar,
)
from comparisons.zone_transfer import sample_dates

SCALE = 10**7
RULES = (*NAMES, "local", "pooled")


def choose(ledger, day, pooled=False):
    """Daily reset permits history for every controller, including unchosen ones."""
    if day < 29 or day > len(ledger):
        raise ValueError("28 settled days and a one-day gap required")
    # Half-open [D-29,D-1) ends on D-2. First maximiser keeps the bid on ties.
    totals = ledger[day - 29 : day - 1].sum(axis=0)
    if pooled:
        return np.full(len(totals), totals.sum(axis=0).argmax())
    return totals.argmax(axis=1)


def read():
    with gzip.open(LEDGER, "rt") as f:
        rows = csv.DictReader(f)
        if rows.fieldnames != ["day", "zone", *NAMES]:
            raise ValueError("unexpected ledger columns")
        for y in YEARS:
            records = []
            for day in calendar(y)[1:]:
                zones = []
                for z in TARGET:
                    r = next(rows)
                    if (r["day"], r["zone"]) != (date.fromordinal(day).isoformat(), z):
                        raise ValueError("day or zone mismatch")
                    zones.append([round(float(r[k]) * SCALE) for k in NAMES])
                records.append(zones)
            yield y, np.asarray(records, dtype=np.int64)
        if next(rows, None) is not None:
            raise ValueError("extra settlement")


def selected(ledger):
    """The first 30 rows are August 2–31. Return chosen indices by day and zone."""
    n, m, q = ledger.shape
    fixed = np.broadcast_to(np.arange(q), (n - 30, m, q))
    adaptive = np.stack(
        [[choose(ledger, i, p) for p in (False, True)] for i in range(30, n)], axis=0
    )
    return np.concatenate((fixed, adaptive.transpose(0, 2, 1)), axis=2)


def stats(diff, draws):
    daily = diff.mean(axis=1)
    leave = (daily.sum() - daily) / (len(daily) - 1)
    low, high = np.quantile(daily[draws].mean(axis=1), [0.025, 0.975])
    return {
        "mean": daily.mean(),
        "low": low,
        "high": high,
        "leave_min": leave.min(),
        "leave_max": leave.max(),
        "wins": int((daily > 0).sum()),
        "ties": int((daily == 0).sum()),
        "losses": int((daily < 0).sum()),
    }


def evaluate():
    for year, ledger in read():
        idx = selected(ledger)
        actual = np.take_along_axis(ledger[30:], idx, axis=2)
        delta = (actual - actual[:, :, :1]) / SCALE
        draws = sample_dates(len(delta), 7, 8001 + year)
        for j, name in enumerate(RULES[1:], 1):
            q = idx[:, :, j]
            for i, zone in enumerate((*TARGET, "ALL")):
                part = slice(None) if zone == "ALL" else slice(i, i + 1)
                picked = q[:, part]
                yield {
                    "year": year,
                    "rule": name,
                    "zone": zone,
                    "zone_days": picked.size,
                    "bid_picks": int((picked == 0).sum()),
                    "changes": int((picked[1:] != picked[:-1]).sum()),
                    **stats(delta[:, part, j], draws),
                }
        # Direct contrast uses identical dates and regions for both selectors.
        yield {
            "year": year,
            "rule": "pooled minus local",
            "zone": "ALL",
            "zone_days": delta.shape[0] * delta.shape[1],
            "bid_picks": "",
            "changes": "",
            **stats((actual[:, :, -1] - actual[:, :, -2]) / SCALE, draws),
        }


def report():
    buf = io.StringIO()
    for j, r in enumerate(evaluate()):
        if not j:
            w = csv.DictWriter(buf, fieldnames=r.keys(), lineterminator="\n")
            w.writeheader()
        w.writerow(
            {k: f"{v:.6f}" if isinstance(v, np.floating) else v for k, v in r.items()}
        )
    return buf.getvalue()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    out = HERE / "comparison.csv"
    text = report()
    if p.parse_args().write:
        out.write_text(text)
    if out.read_text() != text:
        raise ValueError("selector comparison differs")
    print("Verified 3 seasons, 8 price zones and all fixed and adaptive rules.")
