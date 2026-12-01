"""Estimate paired effects with the same date sampled across the three price zones."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from storage_dispatch.controller import POLICIES, WEARS
from storage_dispatch.market import ROOT


def summary(rows):
    design = {
        (r["date"], r["zone"], int(r["intervals"]), int(r["wear"]), r["policy"]): r
        for r in rows
    }
    base = [r for r in rows if r["intervals"] == "40" and r["policy"] == "day_ahead"]
    dates = sorted({r["date"] for r in base})
    rng = np.random.default_rng(80413)
    sampling = rng.integers(0, len(dates), (5000, len(dates)))
    zones = sorted({r["zone"] for r in base})
    by_wear = []
    by_region = []
    by_error = []
    for wear in WEARS:
        b = [r for r in base if int(r["wear"]) == wear]
        diff = defaultdict(list)
        for r in b:
            match = design[(r["date"], r["zone"], 40, int(wear), "feedback")]
            diff[r["date"]].append(float(match["net"]) - float(r["net"]))
        means = np.array([np.mean(diff[d]) for d in dates])
        lo, hi = np.quantile(means[sampling].mean(axis=1), [0.025, 0.975])
        result = {
            "wear": int(wear),
            "paired_gain": float(np.mean(means)),
            "lower": float(lo),
            "upper": float(hi),
        }
        for pol in POLICIES:
            selected = [
                r
                for r in rows
                if r["intervals"] == "40"
                and r["policy"] == pol
                and int(r["wear"]) == wear
            ]
            result[pol] = np.mean([float(r["net"]) for r in selected])
            result[pol + "_throughput"] = np.mean(
                [float(r["throughput"]) for r in selected]
            )
        by_wear.append(result)
        for field, vals, target in (
            ("zone", zones, by_region),
            ("error_band", ["low", "medium", "high"], by_error),
        ):
            for level in vals:
                eligible = [r for r in b if r[field] == level]
                changes = [
                    float(
                        design[(r["date"], r["zone"], 40, int(wear), "feedback")]["net"]
                    )
                    - float(r["net"])
                    for r in eligible
                ]
                target.append(
                    {
                        "wear": int(wear),
                        field: level,
                        "zone_days": len(eligible),
                        "paired_gain": float(np.mean(changes)),
                    }
                )
    sensitivity = []
    for step in (20, 40, 80):
        gains = []
        for r in rows:
            if (
                r["intervals"] != str(step)
                or r["policy"] != "feedback"
                or r["wear"] != "5"
            ):
                continue
            if (r["date"], r["zone"], 20, 5, "day_ahead") not in design:
                continue
            gains.append(
                float(r["net"])
                - float(design[(r["date"], r["zone"], step, 5, "day_ahead")]["net"])
            )
        sensitivity.append(
            {
                "intervals": step,
                "matched_zone_days": len(gains),
                "paired_gain": float(np.mean(gains)),
            }
        )
    return {
        "wear": by_wear,
        "market": by_region,
        "error": by_error,
        "grid": sensitivity,
        "bootstrap_draws": 5000,
        "bootstrap_unit": "whole date with three zones",
    }


def report(out):
    with (out / "daily.csv").open() as f:
        results = summary(list(csv.DictReader(f)))
    (out / "summary.json").write_text(
        json.dumps(results, indent=2, allow_nan=False) + "\n"
    )
    table = np.array([r["paired_gain"] for r in results["error"]]).reshape(4, 3)
    fig, ax = plt.subplots(figsize=(7.0, 4.8), layout="constrained")
    lim = max(0.01, float(np.max(np.abs(table))))
    im = ax.imshow(table, cmap="RdBu", vmin=-lim, vmax=lim, aspect="auto")
    for i in range(4):
        for j in range(3):
            value = table[i, j]
            ax.text(
                j,
                i,
                f"{value:+.2f}",
                ha="center",
                va="center",
                color="white" if abs(value) > 0.56 * lim else "#121c27",
                fontsize=13,
            )
    ax.set_xticks(range(3), ["Low", "Middle", "High"])
    ax.set_yticks(range(4), [f"${w:.0f}" for w in WEARS])
    ax.set_xlabel("Realised forecast error (zone-specific 2023 cutoffs)")
    ax.set_ylabel("Wear cost per MWh of cell throughput")
    ax.set_title("Value of updating the battery schedule", fontweight="bold", pad=12)
    fig.colorbar(im, ax=ax, label="Feedback minus day-ahead ($ / battery-day)")
    fig.savefig(out / "forecast-error-and-wear.png", dpi=175)
    plt.close(fig)
    print(
        "wear  threshold  day-ahead  feedback  hindsight  paired difference [date-cluster 95% interval]"
    )
    for r in results["wear"]:
        print(
            f"{r['wear']:4}  {r['threshold']:9.3f}  {r['day_ahead']:9.3f}  {r['feedback']:8.3f}  {r['hindsight']:9.3f}   {r['paired_gain']:+.3f} [{r['lower']:+.3f}, {r['upper']:+.3f}]"
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "results")
    report(p.parse_args().out)
