"""Reproduce from https://github.com/limingrui679-design/battery-dispatch-mpc/tree/2eb5b16ac9e8a31194c44529b94707042570a1c5."""

import argparse
import csv
import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

FILES = {
    "data/hours.csv.gz": "15ede9dce52a623393722f4530713c17b7746d3a95c00b2edafc3e253fe15c8d",
    "comparisons/amendment-zone-days.csv.gz": "7ebd57399436f44a1a5216015363a62eb27ec6ae584075db616c8ce4c3990531",
    "comparisons/market-2025q1/hours.csv.gz": "2323059ae0c98f3983cab6656fdb27f28bd50ffa5496012e9e6aa38336610888",
    "comparisons/market-2025q1/trajectories.csv.gz": "94e54bb1652e07ab496a8b365bf092cc885a75f8a37c15c8d5c8a9ffa733edf4",
}
HERE = Path(__file__).resolve().parent


def verify_inputs(root):
    for name, digest in FILES.items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected file digest: {name}")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("repo", type=Path, nargs="?", default=Path.cwd())
    cli.add_argument(
        "--write", action="store_true", help="replace the output next to the script"
    )
    args = cli.parse_args()
    root = args.repo.resolve()
    verify_inputs(root)
    result = compute(root)
    out = HERE / "results.json"
    if args.write:
        out.write_text(
            json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        )
    elif not out.exists() or json.loads(out.read_text()) != result:
        raise ValueError(f"Results disagree with {out.name}")
    print(f"Verified {len(FILES)} inputs and {out.name}.")


POLICIES = ("idle", "day_ahead", "amendment_aware", "feedback")
FEES = (0.0, 0.25, 1.0, 2.0)
WEAR = (5, 15, 30)


def resettle(root, market, ledger, year, n_days):
    prices = {}
    with gzip.open(root / market, "rt") as f:
        for r in csv.DictReader(f):
            if r["day"].startswith(year):
                key = (r["day"], r["zone"], int(r["hour"]))
                assert key not in prices
                prices[key] = int(r["real_time_cents_per_mwh"]) / 100
    assert len(prices) == 24 * n_days * 3
    runs = {}
    with gzip.open(root / ledger, "rt") as f:
        for r in csv.DictReader(f):
            key = (r["date"], r["zone"], float(r["fee"]), r["policy"])
            assert key not in runs and key[0].startswith(year)
            path = list(map(int, r["states"].split(":")))
            assert len(path) == 25 and path[0] == path[-1] == 20
            assert min(path) >= 0 and max(path) <= 40
            changes = [path[j + 1] - path[j] for j in range(24)]
            runs[key] = (changes, r)
    assert len(runs) == n_days * 3 * 4 * 3
    ledger = {}
    for (d, z, fee, rule), (changes, row) in runs.items():
        nominated = runs[d, z, fee, "day_ahead"][0]
        amended = sum(a != b for a, b in zip(changes, nominated))
        flow = [(-u / 40 / 0.95 if u > 0 else -u / 40 * 0.95) for u in changes]
        assert max(map(abs, flow)) <= 0.25 + 1e-10
        gross = sum(q * prices[d, z, t] for t, q in enumerate(flow))
        turnover = sum(map(abs, changes)) / 40
        assert amended == int(row["amended_hours"])
        assert abs(gross - float(row["gross_usd"])) < 1e-8
        assert abs(turnover - float(row["throughput_mwh"])) < 1e-8
        assert abs(gross - fee * amended - 5 * turnover - float(row["net_usd"])) < 1e-8
        ledger[d, z, fee, rule] = (gross - fee * amended, turnover)
        ledger[d, z, fee, "idle"] = (0.0, 0.0)
    return ledger


def evaluate(training, test, wear, fee):
    dates = sorted({k[0] for k in training})
    quarter = sorted({k[0] for k in test})
    zones = sorted({k[1] for k in training})

    def net(data, d, z, p):
        margin, turnover = data[d, z, fee, p]
        return margin - wear * turnover

    # A target zone's own 2024 settlements never enter its controller choice.
    picks = {}
    for target in zones:
        scores = {
            p: mean(net(training, d, z, p) for z in zones if z != target for d in dates)
            for p in POLICIES
        }
        picks[target] = max(POLICIES, key=scores.get)
    results = {
        p: [net(test, d, z, p) for d in quarter for z in zones] for p in POLICIES
    }
    results["transfer"] = [net(test, d, z, picks[z]) for d in quarter for z in zones]
    daily = defaultdict(list)
    for d in quarter:
        for z in zones:
            delta = net(test, d, z, "amendment_aware") - net(test, d, z, "day_ahead")
            daily[d].append(delta)
    by_date = {d: mean(v) for d, v in daily.items()}
    best = max(by_date, key=by_date.get)
    wins = sum(v > 1e-8 for v in by_date.values())
    losses = sum(v < -1e-8 for v in by_date.values())
    return {
        "fee": fee,
        "wear": wear,
        "picks": picks,
        "net": {p: round(mean(series), 5) for p, series in results.items()},
        "negative_zone_days": {
            p: sum(v < -1e-8 for v in series)
            for p, series in results.items()
            if p != "idle"
        },
        "aware_minus_day_ahead": {
            "delta": round(mean(by_date.values()), 5),
            "by_zone": {
                z: round(mean(v[i] for v in daily.values()), 5)
                for i, z in enumerate(zones)
            },
            "by_month": {
                m: round(mean(v for d, v in by_date.items() if d[:7] == m), 5)
                for m in sorted({d[:7] for d in quarter})
            },
            "wins_ties_losses": [wins, len(quarter) - wins - losses, losses],
            "best_date": best,
            "best_delta": round(by_date[best], 5),
            "without_best_date": round(
                mean(v for d, v in by_date.items() if d != best), 5
            ),
        },
    }


def compute(root):
    market, ledger, q1_market, q1_ledger = FILES
    training = resettle(root, market, ledger, "2024", 364)
    test = resettle(root, q1_market, q1_ledger, "2025", 89)
    assert max(k[0] for k in training) < min(k[0] for k in test)
    sweep = [evaluate(training, test, w, f) for w in WEAR for f in FEES]
    assert round(sweep[2]["net"]["day_ahead"], 2) == 25.58
    assert round(sweep[2]["net"]["amendment_aware"], 2) == 25.68
    return {
        "training_dates": 364,
        "test_dates": 89,
        "test_zone_days": 267,
        "verified_active_trajectories": (364 + 89) * 3 * 4 * 3,
        "scenarios": sweep,
    }


if __name__ == "__main__":
    main()
