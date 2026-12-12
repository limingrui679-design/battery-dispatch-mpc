"""Re-settle archived hourly paths and verify paired comparisons independently."""

import csv
import gzip
import hashlib
import math
from collections import defaultdict
from datetime import date
from itertools import pairwise
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def close(a, b, tol=1e-6):
    if not math.isclose(float(a), float(b), rel_tol=0, abs_tol=tol):
        raise ValueError(f"cash flow or comparison mismatch: {a} != {b}")


def read_market(path=ROOT / "data/hours.csv.gz"):
    market = defaultdict(dict)
    with gzip.open(path, "rt") as stream:
        for r in csv.DictReader(stream):
            market[(r["day"], r["zone"])][int(r["hour"])] = (
                int(r["day_ahead_cents_per_mwh"]),
                int(r["real_time_cents_per_mwh"]),
            )
    return market


def partition(market):
    dates = {}
    for day, zone in market:
        if day.startswith("2024-") and set(market[day, zone]) == set(range(24)):
            dates.setdefault(day, set()).add(zone)
    months = defaultdict(list)
    for day, zones in dates.items():
        if zones == {"N.Y.C.", "LONGIL", "WEST"}:
            months[day[5:7]].append(day)
    selected = set()
    for days in months.values():
        selected.update(
            sorted(
                days,
                key=lambda d: hashlib.sha256(("battery-731|" + d).encode()).digest(),
            )[:8]
        )
    return {
        day: "reference96" if day in selected else "followup"
        for days in months.values()
        for day in days
    }


def resettle(market, panels, path=ROOT / "comparisons/amendment-zone-days.csv.gz"):
    results = {}
    previous = {}
    with gzip.open(path, "rt") as stream:
        for row in csv.DictReader(stream):
            day, zone, policy = row["date"], row["zone"], row["policy"]
            fee = float(row["fee"])
            key = day, zone, fee, policy
            if key in results or panels[day] != row["panel"]:
                raise AssertionError(f"duplicate or wrong panel: {key}")
            states = tuple(map(int, row["states"].split(":")))
            if (
                len(states) != 25
                or states[0] != 20
                or states[-1] != 20
                or not all(0 <= s <= 40 for s in states)
            ):
                raise AssertionError(f"infeasible state trajectory: {key}")
            moves = tuple(b - a for a, b in pairwise(states))
            # Buy at 1/0.95 grid units per charge unit, sell at 0.95 per discharge unit.
            flow = tuple(-d / 38 if d > 0 else -19 * d / 800 for d in moves)
            if max(map(abs, flow)) > 0.25 + 1e-12:
                raise AssertionError(f"power cap: {key}")
            if fee == 0:
                previous[day, zone, policy] = moves
            if (
                policy in ("day_ahead", "feedback")
                and moves != previous[day, zone, policy]
            ):
                raise AssertionError(f"a price-only policy changed with fee: {key}")
            if (
                policy == "amendment_aware"
                and fee == 0
                and moves != previous[day, zone, "feedback"]
            ):
                raise AssertionError(f"zero-fee identity: {key}")
            planned = previous[day, zone, "day_ahead"]
            amended = sum(a != b for a, b in zip(moves, planned))
            turnover = sum(map(abs, moves)) / 40
            gross = sum(x * market[day, zone][h][1] / 100 for h, x in enumerate(flow))
            net = gross - 5 * turnover - fee * amended
            for name, value in (
                ("amended_hours", amended),
                ("gross_usd", gross),
                ("net_usd", net),
                ("throughput_mwh", turnover),
            ):
                close(row[name], value, 1e-8)
            results[key] = (net, amended)
    expected = {
        (d, z, f, p)
        for d in panels
        for z in ("WEST", "N.Y.C.", "LONGIL")
        for f in (0.0, 0.25, 1.0, 2.0)
        for p in ("day_ahead", "feedback", "amendment_aware")
    }
    if set(results) != expected:
        raise AssertionError("incomplete set of markets, panels, scenarios or policies")
    return results


def check_summaries(panels, results):
    zones = ("WEST", "N.Y.C.", "LONGIL")
    checked = set()
    with (ROOT / "comparisons/amendment-summary.csv").open() as stream:
        for row in csv.DictReader(stream):
            panel, fee, policy = row["panel"], float(row["fee"]), row["policy"]
            key = panel, fee, policy
            if key in checked:
                raise AssertionError(key)
            checked.add(key)
            days = sorted(d for d in panels if panels[d] == panel)

            def fetch(fee, policy, idx, days=days):
                return np.array(
                    [
                        np.mean([results[d, z, fee, policy][idx] for z in zones])
                        for d in days
                    ]
                )

            money = fetch(fee, policy, 0)
            close(row["dates"], len(days))
            close(row["zone_days"], len(days) * len(zones))
            close(row["mean_net_usd"], money.mean())
            close(row["mean_amended_hours"], fetch(fee, policy, 1).mean())
            if policy == "feedback":
                close(
                    row["feedback_break_even_fee"],
                    (fetch(0, "feedback", 0) - fetch(0, "day_ahead", 0)).sum()
                    / fetch(0, "feedback", 1).sum(),
                )
            elif row["feedback_break_even_fee"]:
                raise AssertionError(key)
            # Draw the same strata once for each contrast and carry all three zone settlements together.
            rng = np.random.default_rng(4261)
            samples = []
            for month in range(1, 13):
                indices = np.array(
                    [
                        i
                        for i, d in enumerate(days)
                        if date.fromisoformat(d).month == month
                    ]
                )
                samples.append(
                    indices[rng.integers(0, len(indices), size=(2000, len(indices)))]
                )
            for base in ("feedback", "day_ahead"):
                gain = money - fetch(fee, base, 0)
                sampled = sum(gain[block].sum(axis=1) for block in samples) / len(days)
                low, high = np.percentile(sampled, [2.5, 97.5])
                for name, value in (
                    ("gain", gain.mean()),
                    ("ci_low", low),
                    ("ci_high", high),
                    ("wins", sum(gain > 1e-8)),
                    ("ties", sum(abs(gain) <= 1e-8)),
                    ("losses", sum(gain < -1e-8)),
                ):
                    close(row[f"{base}_{name}"], value)
    required = {
        (p, f, s)
        for p in set(panels.values())
        for f in (0.0, 0.25, 1.0, 2.0)
        for s in ("day_ahead", "feedback", "amendment_aware")
    }
    if checked != required:
        raise AssertionError("incomplete summary")


def main():
    market = read_market()
    panels = partition(market)
    results = resettle(market, panels)
    check_summaries(panels, results)
    print(f"Repriced {len(results):,} state paths and checked all 24 summaries.")


if __name__ == "__main__":
    main()
