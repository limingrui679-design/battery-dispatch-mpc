"""Audit archived schedules from integer states and raw prices; independently solve perfect foresight."""

import argparse
import csv
import gzip
import hashlib
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from storage_dispatch.controller import POLICIES, WEARS, Grid, dispatch
from storage_dispatch.market import ROOT, ZONES, calibrate, history, prices, select_days


def assert_close(a, b, tol=2e-7):
    if abs(a - b) > tol or not np.isfinite([a, b]).all():
        raise ValueError(f"{a} vs {b}")


def integer_reference(price, wear, n):
    """Independent MILP: integer charging/discharging ticks plus one mode per settlement hour."""
    h = len(price)
    e = np.eye(h)
    prefix = np.tril(np.ones((h, h)))
    z = np.zeros((h, h))
    cmax = int(np.floor(0.25 * 0.95 * n + 1e-9))
    dmax = int(np.floor(0.25 / 0.95 * n + 1e-9))
    objective = np.r_[
        (price / 0.95 + wear) / n, (-price * 0.95 + wear) / n, np.zeros(h)
    ]
    matrix = np.vstack(
        (
            np.c_[prefix, -prefix, z],
            np.c_[e, z, -cmax * e],
            np.c_[z, e, dmax * e],
            np.r_[np.ones(h), -np.ones(h), np.zeros(h)][None, :],
        )
    )
    lower = np.r_[np.full(h, -n / 2), np.full(2 * h, -np.inf), 0]
    upper = np.r_[np.full(h, n / 2), np.zeros(h), np.full(h, dmax), 0]
    sol = milp(
        objective,
        integrality=np.ones(3 * h),
        bounds=Bounds(
            np.zeros(3 * h), np.r_[np.full(h, cmax), np.full(h, dmax), np.ones(h)]
        ),
        constraints=LinearConstraint(matrix, lower, upper),
        options={"mip_rel_gap": 0.0, "time_limit": 45.0},
    )
    if not sol.success:
        raise ValueError(sol.message)
    return -sol.fun


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "results")
    a = p.parse_args()
    data = prices()
    fit = calibrate(data)
    dates = select_days(data)
    design = json.loads((a.out / "design.json").read_text())
    coverage = json.loads((ROOT / "data/coverage.json").read_text())
    assert len(ZONES) == len(data) == 3 and len(dates) == 96
    assert (
        hashlib.sha256(
            gzip.decompress((ROOT / "data/hours.csv.gz").read_bytes())
        ).hexdigest()
        == coverage["uncompressed_sha256"]
    )
    assert coverage["matched_zone_hours"] == sum(map(len, data.values())) * 24
    assert len(json.loads((ROOT / "data/sources.json").read_text())) == 48
    days = [date.fromordinal(d).isoformat() for d in dates]
    assert days == design["dates"]
    grid_days = {min(s for s in days if int(s[5:7]) == m) for m in range(1, 13)}
    assert sorted(grid_days) == design["grid_sensitivity_dates"]
    with (a.out / "daily.csv").open() as f:
        daily = list(csv.DictReader(f))
    metrics = defaultdict(dict)
    seen = set()
    max_gap = 0.0
    count = 0
    integer_checks = 0
    with gzip.open(a.out / "actions.jsonl.gz", "rt") as f:
        for row, line in zip(daily, f, strict=True):
            tr = json.loads(line)
            d, z, policy = row["date"], row["zone"], row["policy"]
            n = int(row["intervals"])
            w = int(row["wear"])
            k = date.fromisoformat(d).toordinal()
            key = (d, z, n, w, policy)
            assert key not in seen and d in days and z in ZONES and policy in POLICIES
            seen.add(key)
            assert (
                tuple(tr[i] for i in ("date", "zone", "intervals", "wear", "policy"))
                == key
            )
            assert n == 40 and w in WEARS or n in (20, 80) and w == 5 and d in grid_days
            states = tr["state_ticks"]
            assert len(states) == 25 and all(
                type(s) is int and 0 <= s <= n for s in states
            )
            assert states[0] == states[-1] == n // 2
            deltas = np.diff(states) / n
            buy = np.maximum(deltas, 0) / 0.95
            sell = np.maximum(-deltas, 0) * 0.95
            assert max(np.max(buy), np.max(sell)) <= 0.25 + 1e-10
            da, rt = data[z][k].T
            gross = np.dot(sell - buy, rt)
            wear = np.abs(deltas).sum()
            net = gross - w * wear
            for field, computed in (
                ("gross", gross),
                ("throughput", wear),
                ("net", net),
                ("import_mwh", sum(buy)),
                ("export_mwh", sum(sell)),
            ):
                assert_close(float(row[field]), computed)
            rmse = np.sqrt(np.mean((da - rt) ** 2))
            assert_close(float(row["rmse"]), rmse)
            expected = (
                "low"
                if rmse <= fit[z].rmse_low
                else "medium"
                if rmse <= fit[z].rmse_high
                else "high"
            )
            assert row["error_band"] == expected
            for h, signal in enumerate(tr["forecast"]):
                counter = h - 2
                shift, hr = divmod(counter, 24)
                past = data[z].get(k + shift)
                projected = da[h]
                if policy == "hindsight":
                    projected = rt[h]
                if past is not None and policy == "feedback":
                    residual = np.clip(
                        past[hr, 1] - past[hr, 0], fit[z].clip_low, fit[z].clip_high
                    )
                    projected += fit[z].rho ** 2 * residual
                assert_close(signal, projected)
            assert len(tr["forecast"]) == 24
            metrics[(d, z, n, w)][policy] = net
            count += 1
    assert count == len(seen) == 6120 and design["hourly_actions"] == 24 * count
    for (d, z, n, w), values in metrics.items():
        assert (
            set(values) == set(POLICIES)
            and max(values.values()) <= values["hindsight"] + 1e-7
        )
        assert_close(values["open_replan"], values["day_ahead"])
        if n == 40 and w == 5 and d in grid_days and int(d[5:7]) in (1, 4, 7, 10):
            price = data[z][date.fromisoformat(d).toordinal()][:, 1]
            gap = abs(integer_reference(price, w, n) - values["hindsight"])
            max_gap = max(max_gap, gap)
            assert_close(gap, 0)
            integer_checks += 1
    assert integer_checks == 12
    # Mutate every unseen settlement, including the immediately preceding unpublished hour.
    checks = 0
    grid = Grid()
    for z in ZONES:
        k = dates[0]
        da, rt = data[z][k].T
        for cut in (0, 7, 17, 23):
            for policy in ("threshold", "day_ahead", "open_replan", "feedback"):
                mutated = data[z][k].copy()
                mutated[max(cut - 1, 0) :, 1] += np.linspace(
                    190, 390, 24 - max(cut - 1, 0)
                )
                original = dispatch(
                    grid, da, rt, history(data[z], k), fit[z], 5, policy
                )
                fake = dispatch(
                    grid,
                    da,
                    mutated[:, 1],
                    history({**data[z], k: mutated}, k),
                    fit[z],
                    5,
                    policy,
                )
                assert fake.states[: cut + 2] == original.states[: cut + 2]
                checks += 1
    toy = np.array([-20.0, -15.0, 10.0, 70.0, 100.0, 5.0])
    _, v = grid.solve(toy, 5, full=True)
    assert_close(integer_reference(toy, 5, 40), v[grid.target])
    print(
        f"Audited {count:,} schedules and {24 * count:,} hourly settlements; {integer_checks} held-out MILPs plus negative-price control; maximum gap {max_gap:.10f}; {checks} future-price interventions."
    )


if __name__ == "__main__":
    main()
