"""Two complete, calendar-matched winters with 2023-only frozen calibration."""
import argparse
import gzip
import hashlib
import importlib.util
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
PINS = {
    "data/hours.csv.gz": "cb15f5c58981573f3ac4022f6be9710097e996b95fe6ecba5069ff28558df572",
    "comparisons/market-2025q1/hours.csv.gz": "ca0ab0e823a9e40650089e882b135fbd4ca4bee1f7c5ce1b1ab08685a42717cf",
    "storage_dispatch/controller.py": "695f2cd0aab57ec0e6b2b7e92577e6024cd8ea80fb08d223729600b597c0ac12",
    "storage_dispatch/market.py": "7a5069acfce224e245f630509e0eb1bcb21ac0179d9b839cdb914e347a6fa14a",
    "product/validation/replication/experiment.py": "c01d6dec513f2287964f096e4454879cd3933e1d739d33cc9dcaafe42957068c",
}
NEW = "dc2e3eda784c0ea90939cfdb13b7f70c94e81637d955850f0d08ee4163e3b05d"
WEARS = (5, 15, 30)
WINTERS = ("2024/25", "2025/26")


def fetch_panel(root, cache):
    from storage_dispatch.market import prices
    from tools.source import extract, fetch

    for f, pin in PINS.items():
        data = (root / f).read_bytes()
        if hashlib.sha256(gzip.decompress(data) if f.endswith(".gz") else data).hexdigest() != pin:
            raise ValueError(f"Unexpected input for {f}")
    path = root / "product/validation/replication/experiment.py"
    spec = importlib.util.spec_from_file_location("spring", path)
    previous = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(previous)
    assert previous.WEAR == WEARS
    tasks = [(month, side) for month in ("202511", "202512", "202601", "202602")
             for side in ("da", "rt")]
    pins = json.loads((HERE / "sources.json").read_text())
    cache.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        sources = dict(pool.map(lambda t: fetch(t, cache, pins), tasks))
    if sources != pins:
        raise ValueError("Unexpected market source")
    with TemporaryDirectory() as tmp:
        extract(cache, sources, Path(tmp))
        winter = Path(tmp) / "hours.csv.gz"
        assert hashlib.sha256(gzip.decompress(winter.read_bytes())).hexdigest() == NEW
        newest = prices(winter)
    raw, q1 = prices(root / "data/hours.csv.gz"), prices(root / "comparisons/market-2025q1/hours.csv.gz")
    assert set(raw) == set(q1) == set(newest) == {"LONGIL", "N.Y.C.", "WEST"}
    for z in raw:
        assert not set(raw[z]).intersection(q1[z]) and not set(q1[z]).intersection(newest[z])
        raw[z].update(q1[z])
        raw[z].update(newest[z])
    return raw, previous.verify


def replay(root, cache):
    from storage_dispatch.controller import Grid, dispatch
    from storage_dispatch.market import calibrate, history

    data, verify = fetch_panel(root, cache)
    training = {z: {d: x for d, x in obs.items() if date.fromordinal(d).year == 2023}
                for z, obs in data.items()}
    dates = sorted(set.intersection(*(set(d) for d in training.values())))
    cal = calibrate(training)
    cutoff = float(np.quantile([max(data[z][d][:, 1].max() for z in data) for d in dates], 0.95))
    assert calibrate(data) == cal
    grid = Grid()
    paths = np.empty((2, 90, 3, 3, 4))
    peaks = np.empty((2, 90))
    days = []
    for i, y in enumerate((2024, 2025)):
        days.append(list(range(date(y, 12, 1).toordinal(), date(y + 1, 3, 1).toordinal())))
        assert len(days[i]) == 90
        for j, day in enumerate(days[i]):
            peaks[i, j] = max(data[z][day][:, 1].max() for z in data)
            for k, zone in enumerate(sorted(data)):
                da, rt = data[zone][day].T
                signal = history(data[zone], day, lag=2)
                last = data[zone][day - 1]
                assert np.allclose(signal, np.r_[last[-2:, 1] - last[-2:, 0], (rt - da)[:-2]])
                for wi, wear in enumerate(WEARS):
                    inputs = (grid, da, rt, signal, cal[zone], wear)
                    fixed = dispatch(*inputs, "day_ahead", amendment_fee=0)
                    hourly = dispatch(*inputs, "amendment_aware", amendment_fee=1)
                    verify(fixed, fixed, rt, wear)
                    verify(hourly, fixed, rt, wear)
                    if j == 0:
                        changed = dispatch(grid, da, -rt, signal, cal[zone], wear,
                                           "amendment_aware", amendment_fee=1)
                        assert changed.states == hourly.states
                    paths[i, j, k, wi] = fixed.profit, hourly.profit, hourly.amended_hours, hourly.throughput
    assert all(date.fromordinal(a).strftime("%m%d") == date.fromordinal(b).strftime("%m%d")
               for a, b in zip(*days))
    return paths, peaks, cutoff, len(dates), days


def r(x):
    return round(float(x), 5)


def stats(days, bid, plan):
    diff = plan - bid
    n = int(np.ceil(len(plan) * 0.1))
    return {
        "dates": len(plan),
        "day_ahead_mean": r(bid.mean()), "hourly_mean": r(plan.mean()), "difference": r(diff.mean()),
        "wins": int(sum(diff > 1e-8)), "losses": int(sum(diff < -1e-8)),
        "hourly_below_idle": int(sum(plan < -1e-8)), "tail_days": n,
        "day_ahead_bottom_tenth": r(np.sort(bid)[:n].mean()),
        "hourly_bottom_tenth": r(np.sort(plan)[:n].mean()),
        "paired_bottom_tenth": r(np.sort(diff)[:n].mean()),
        "hourly_low": r(min(plan)), "worst_day": date.fromordinal(int(days[np.argmin(plan)])).isoformat(),
    }


def compute(paths, peaks, cutoff, n_train, dates):
    data = {"train_days": n_train, "peak_threshold": r(cutoff), "winters": {}, "paired_year_change": {}}
    series = []
    for i, label in enumerate(WINTERS):
        days = np.array(dates[i])
        spike = peaks[i] > cutoff
        book = {"daily_peak": list(map(r, peaks[i])), "spike_dates": int(spike.sum()), "by_wear": {}}
        winter = []
        for w, wear in enumerate(WEARS):
            outcomes = paths[i, :, :, w]
            bid, hourly, edits, energy = outcomes.mean(axis=1).T
            whole = stats(days, bid, hourly)
            cool = stats(days[~spike], bid[~spike], hourly[~spike])
            hot = stats(days[spike], bid[spike], hourly[spike])
            assert abs(whole["hourly_mean"] - np.average([cool["hourly_mean"], hot["hourly_mean"]],
                       weights=[cool["dates"], hot["dates"]])) < 1.1e-5
            winter.append(hourly - bid)
            book["by_wear"][str(wear)] = {
                "all": whole, "spike": hot, "other": cool, "mean_amended_hours": r(edits.mean()),
                "mean_internal_mwh": r(energy.mean()), "daily_day_ahead": list(map(r, bid)),
                "daily_hourly": list(map(r, hourly)),
            }
        data["winters"][label] = book
        series.append(np.array(winter))
    draw = np.random.default_rng(731).integers(90, size=(10000, 13))
    ids = ((draw[:, :, None] + np.arange(7)) % 90).reshape(-1, 91)[:, :90]
    for cost, delta in zip(WEARS, series[1] - series[0]):
        boot = delta[ids].mean(axis=1)
        data["paired_year_change"][str(cost)] = {
            "hourly_advantage_change": r(delta.mean()),
            "week_resample": list(map(r, np.quantile(boot, [0.025, 0.975]))),
        }
    return data


def report(data):
    rows = []
    for y in WINTERS:
        for w in WEARS:
            info = data["winters"][y]["by_wear"][str(w)]
            rows.append([f"{y} · ${w}/MWh", info["all"]["hourly_bottom_tenth"],
                         f"Mean ${info['all']['hourly_mean']:.2f} · worst date ${info['all']['hourly_low']:.2f}"])
    return {
        "title": "What did the worst winter dispatch days cost?",
        "answer": "At $30/MWh wear, hourly dispatch averaged +$4.72 per zone-day in winter 2025/26. Its worst nine dates averaged −$28.52 versus −$14.17 a year earlier, with a $111.42 loss on January 25.",
        "metric": "Hourly policy, worst 9 days (USD per zone-day)",
        "unit": "", "digits": 2, "rows": rows,
        "method": "Pair 90 calendar dates in two December–February winters. Keep the 2023 predictor, two-hour delay and $1 change fee fixed. Solve both policies at each wear rate and average three zones per date. A spike day exceeds the 2023 95th percentile of daily maximum real-time prices.",
        "boundary": "These simulations settle a price-taking 1 MWh device at historical real-time prices. Spike labels are retrospective. Two winters provide limited independent weather episodes.",
        "source": "NYISO zonal day-ahead and real-time hourly LBMP",
        "sourceUrl": "https://www.nyiso.com/energy-market-operational-data",
        "details": data,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--cache", type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    sys.path.insert(0, str(a.root.resolve()))
    with TemporaryDirectory() as td:
        results = report(compute(*replay(a.root, a.cache or Path(td))))
    path = HERE / "results.json"
    if a.check:
        if json.loads(path.read_text()) != results:
            raise SystemExit("Battery result mismatch")
    else:
        path.write_text(json.dumps(results, indent=2) + "\n")
    print(results["answer"])
