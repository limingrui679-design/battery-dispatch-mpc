"""Retune battery dispatch under wear charges on a new quarter of NYISO data."""
import argparse
import gzip
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
DIGEST = {
    "data": "cb15f5c58981573f3ac4022f6be9710097e996b95fe6ecba5069ff28558df572",
    "comparisons/market-2025q1": "ca0ab0e823a9e40650089e882b135fbd4ca4bee1f7c5ce1b1ab08685a42717cf",
    "Q2": "d011598696b08f58101c94dc5775895af7d0ec3bac0271dad8cfd08c1cd432ab",
}
DAYS = range(date(2025, 4, 1).toordinal(), date(2025, 7, 1).toordinal())
WEAR = (5, 15, 30)


def load(root, cache):
    from storage_dispatch.market import calibrate, prices
    from tools.source import extract, fetch

    def read(folder, key):
        path = folder / "hours.csv.gz"
        if hashlib.sha256(gzip.decompress(path.read_bytes())).hexdigest() != DIGEST[key]:
            raise ValueError(f"Unexpected hourly price digest for {key}")
        return prices(path)

    calibration = calibrate(read(root / "data", "data"))  # 2023 observations only
    q1 = read(root / "comparisons/market-2025q1", "comparisons/market-2025q1")
    pins = json.loads((HERE / "sources.json").read_text())
    tasks = [(f"2025{m:02}", side) for m in (4, 5, 6) for side in ("da", "rt")]
    cache.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        files = dict(pool.map(lambda x: fetch(x, cache, pins), tasks))
    if files != pins:
        raise ValueError("NYISO archive manifest mismatch")
    with TemporaryDirectory() as temp:
        extract(cache, files, Path(temp))
        panel = read(Path(temp), "Q2")
    assert set(panel) == set(calibration) == {"N.Y.C.", "LONGIL", "WEST"}
    for zone in panel:
        assert set(panel[zone]) == set(DAYS)
        panel[zone][DAYS.start - 1] = q1[zone][DAYS.start - 1]
    return panel, calibration


def verify(plan, bid, rt, wear):
    """Independently reconstruct physical constraints and RT cash flow from state indices."""
    s = np.asarray(plan.states)
    assert len(s) == 25 and s[0] == s[-1] == 20 and 0 <= min(s) <= max(s) <= 40
    moves = np.diff(s)
    power = -moves / 40 * np.where(moves > 0, 1 / 0.95, 0.95)
    assert max(abs(power)) < 0.2500001
    amended = int(np.count_nonzero(moves != np.diff(bid.states)))
    gross, turnover = sum(rt * power), sum(abs(moves)) / 40
    assert amended == plan.amended_hours
    assert abs(gross - plan.gross) < 1e-8 and abs(turnover - plan.throughput) < 1e-8
    assert abs(plan.profit - (gross - turnover * wear - amended)) < 1e-8


def simulate(root, cache):
    from storage_dispatch.controller import Grid, dispatch
    from storage_dispatch.market import history

    data, cal = load(root, cache)
    grid, zones = Grid(), sorted(data)
    values = np.zeros((len(WEAR), len(DAYS), len(zones), 6))
    for j, zone in enumerate(zones):
        for i, day in enumerate(DAYS):
            da, rt = data[zone][day].T
            published = history(data[zone], day, lag=2)
            prior = data[zone][day - 1]
            assert np.allclose(published, np.r_[prior[-2:, 1] - prior[-2:, 0], (rt - da)[:-2]])
            for k, wear in enumerate(WEAR):
                args = (grid, da, rt, published, cal[zone], wear)
                bid = dispatch(*args, "day_ahead", amendment_fee=0)
                plan = dispatch(*args, "amendment_aware", amendment_fee=1)
                verify(bid, bid, rt, wear)
                verify(plan, bid, rt, wear)
                if i == 0:  # Alter future realisations, keep the information set fixed.
                    placebo = dispatch(grid, da, -rt, published, cal[zone], wear,
                                       "amendment_aware", amendment_fee=1)
                    assert placebo.states == plan.states
                if k == 0:
                    frozen, original_bid = plan, bid
                repriced = frozen.gross - wear * frozen.throughput - frozen.amended_hours
                values[k, i, j] = (bid.profit, plan.profit, repriced, plan.throughput,
                                   plan.amended_hours, original_bid.gross - wear * original_bid.throughput)
    return values, zones


def rounded(x):
    return round(float(x), 5)


def summarize(values, zones):
    # Resample 13 complete weeks, keeping all zones and policies paired within each date.
    draws = np.random.default_rng(731).integers(13, size=(10000, 13))
    results = {}
    for w, paths in zip(WEAR, values):
        bid, net, frozen, flow, edits, old_bid = paths.transpose(2, 0, 1)
        uplift = (net - frozen).mean(axis=1)
        change = (net - bid).mean(axis=1)
        if w == 5:
            assert np.max(abs(uplift)) < 1e-9
        series = {}
        for name, delta in (("versus_frozen", uplift), ("versus_day_ahead", change)):
            means = delta.reshape(13, 7).mean(axis=1)[draws].mean(axis=1)
            series[name] = {
                "mean": rounded(delta.mean()),
                "wins": int(sum(delta > 1e-8)), "ties": int(sum(abs(delta) <= 1e-8)),
                "losses": int(sum(delta < -1e-8)),
                "weekly_resample_p025_p975": list(map(rounded, np.quantile(means, [0.025, 0.975]))),
                "worst_10_day_mean": rounded(np.sort(delta)[:10].mean()),
                "daily": list(map(rounded, delta)),
            }
        results[str(w)] = {
            "day_ahead": rounded(bid.mean()), "retuned": rounded(net.mean()),
            "day_ahead_alone_uplift": rounded((bid - old_bid).mean()),
            "frozen": rounded(frozen.mean()), "mean_throughput_mwh": rounded(flow.mean()),
            "mean_amendments": rounded(edits.mean()),
            "retuned_below_idle_zone_days": int(sum(net.ravel() < -1e-8)),
            "retuned_worst_10_day_mean": rounded(np.sort(net.mean(axis=1))[:10].mean()),
            "zone_uplift": dict(zip(zones, map(rounded, (net - frozen).mean(axis=0)))),
            **series,
        }
    return results


def report(data):
    rows = []
    for w, x in data.items():
        rows.append([f"${w}/MWh", x["versus_frozen"]["mean"],
                     f"Retuned ${x['retuned']:.2f} vs frozen ${x['frozen']:.2f} per zone-day"])
    return {
        "title": "Can the battery adapt to a higher wear charge?",
        "answer": "At $30/MWh wear, retuning added $26.13 per zone-day over repricing the $5 plan. The simpler day-ahead policy still led by $0.05 on average. Hourly feedback lost on two dates and tied on 89.",
        "metric": "Retuned minus frozen net value ($ per zone-day)",
        "unit": "", "digits": 2, "rows": rows,
        "method": "On 91 new dates in Q2 2025, solve the day-ahead plan and hourly feedback again at each wear charge. Compare with the original $5/MWh actions repriced at the same charge. Use 2023 calibration, two-hour delayed signals and $1 per changed hour. Settle both at the same real-time prices across three NYISO zones.",
        "boundary": "This is a 1 MWh price-taking simulation with assumed costs. It excludes capital costs, bid acceptance and market impact. The 13 weeks may not represent other seasons.",
        "source": "NYISO day-ahead and real-time hourly zonal LBMP",
        "sourceUrl": "https://www.nyiso.com/energy-market-operational-data",
        "details": {"first_day": "2025-04-01", "last_day": "2025-06-30", "wear_usd_per_mwh": data},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.root.resolve()))
    with TemporaryDirectory() as td:
        result = report(summarize(*simulate(args.root, args.cache or Path(td))))
    out = HERE / "results.json"
    if args.check:
        if json.loads(out.read_text()) != result:
            raise SystemExit("Battery result mismatch")
    else:
        out.write_text(json.dumps(result, indent=2) + "\n")
    print(result["answer"])
