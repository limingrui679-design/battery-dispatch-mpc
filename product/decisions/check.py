"""Replay single-day and contiguous seven-day holes in the selection archive."""

import csv
import gzip
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1] / "comparisons/zone_selection"
SCALE = 10_000_000


def rows(p):
    opener = gzip.open if p.suffix == ".gz" else open
    with opener(p, "rt", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def series(year, pooled, ledger):
    start = date(year, 8, 2)
    dates = [(start + timedelta(days=d)).isoformat() for d in range(91)]
    zones = sorted({r["zone"] for r in ledger})
    # Integer units avoid switching policies on floating-point ties.
    keys = list(ledger[0])[2:]
    data = {
        (r["day"], r["zone"]): [int(Decimal(r[k]) * SCALE) for k in keys]
        for r in ledger
        if r["day"].startswith(str(year))
    }
    if len(zones) != 8 or len(keys) != 4 or len(data) != 728:
        raise ValueError("Invalid seasonal panel")
    profit = [[data[d, z] for z in zones] for d in dates]
    prefix = [[[0] * 4 for _ in zones]]
    for day in profit:
        prefix.append(
            [
                [x + y for x, y in zip(a, b, strict=True)]
                for a, b in zip(prefix[-1], day, strict=True)
            ]
        )

    def decision(i, left=0, right=0):
        start, end = i - 29, i - 1
        # No backfilling the hole. D-1 is never available for selection.
        lo = max(start, left)
        hi = min(end, right)
        scores = [
            [
                prefix[end][z][j]
                - prefix[start][z][j]
                - (prefix[hi][z][j] - prefix[lo][z][j] if lo < hi else 0)
                for j in range(4)
            ]
            for z in range(8)
        ]
        if pooled:
            scores = [[sum(col) for col in zip(*scores, strict=True)]] * 8
        choices = [s.index(max(s)) for s in scores]
        return choices, sum(
            v[k] - v[0] for v, k in zip(profit[i], choices, strict=True)
        )

    base = {i: decision(i) for i in range(30, 91)}
    total = sum(res for _, res in base.values())

    def mean(p, n):
        return round(p / (n * 8 * SCALE), 6)

    cases = []
    for width in (1, 7):
        for first in range(30, 92 - width):
            end = first + width
            dropped = sum(base[d][1] for d in range(first, end))
            revised = total - dropped
            changed = 0
            for d in range(end, min(91, end + 29)):
                after, value = decision(d, first, end)
                before, old = base[d]
                changed += sum(x != y for x, y in zip(before, after, strict=True))
                revised += value - old
            cases.append(
                [
                    dates[first],
                    dates[end - 1],
                    mean(dropped, width),
                    mean(total - dropped, 61 - width),
                    mean(revised, 61 - width),
                    changed,
                ]
            )
    return {"mean": mean(total, 61), "cases": cases}


def build():
    ledger = rows(ROOT / "profit.csv.gz")
    if len(ledger) != 2184:
        raise ValueError("Unexpected profit vector count")
    study = {}
    for year in (2024, 2025, 2026):
        for rule in ("local", "pooled"):
            study[f"{year}-{rule}"] = series(year, rule == "pooled", ledger)
    for row in rows(ROOT / "comparison.csv"):
        if row["zone"] == "ALL" and row["rule"] in ["local", "pooled"]:
            key = row["year"] + "-" + row["rule"]
            if abs(study[key]["mean"] - float(row["mean"])) > 1.1e-6:
                raise ValueError(key)
    lookup = {(r["date"], r["rule"]): r for r in rows(ROOT / "influence.csv")}
    if len(lookup) != 366:
        raise ValueError("Missing daily checks")
    for k, s in study.items():
        for start, _, gain, score, both, changes in s["cases"][:61]:
            row = lookup[start, k.split("-")[1]]
            expected = [
                row[x]
                for x in (
                    "date_gain",
                    "omit_score",
                    "omit_score_and_history",
                    "later_choices_changed",
                )
            ]
            if any(
                abs(x - float(y)) > 1.1e-6
                for x, y in zip((gain, score, both, changes), expected, strict=True)
            ):
                raise ValueError((k, start))
    return study


def main():
    import json
    import sys

    out = HERE.parent / "public" / "decision-data.js"
    args = sys.argv[1:]
    if args not in ([], ["--write"]):
        raise SystemExit("Expected no arguments or --write for a rebuild")
    payload = build()
    content = (
        "export const measurements = "
        + json.dumps(payload, separators=(",", ":"), allow_nan=False)
        + ";\n"
    )
    if args == ["--write"]:
        out.write_text(content, encoding="utf-8")
    if content != out.read_text(encoding="utf-8"):
        raise ValueError("Replay differs from the delivered data")
    print("Verified decision study · 8 zones and 696 gaps")


if __name__ == "__main__":
    main()
