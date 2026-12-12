"""Evaluate frozen 2024 controller choices on the next quarter of NYISO prices."""

import argparse
import csv
import gzip
import hashlib
import io
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from comparisons import amendments
from comparisons.prior_days import ORDER
from comparisons.check_amendments import read_market, resettle
from storage_dispatch.market import prices
from tools.source import extract, fetch

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "comparisons/market-2025q1"


def recover(cache):
    pins = json.loads((DATA / "sources.json").read_text())
    tasks = [(f"2025{month:02}", key) for month in range(1, 4) for key in ("da", "rt")]
    cache.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        archives = dict(pool.map(lambda task: fetch(task, cache, pins), tasks))
    if archives != pins:
        raise ValueError("Source archives differ from their registered manifests")
    with TemporaryDirectory() as folder:
        dest = Path(folder)
        extract(cache, archives, dest)
        if (dest / "coverage.json").read_bytes() != (
            DATA / "coverage.json"
        ).read_bytes():
            raise ValueError("Market coverage differs")
        if gzip.decompress((dest / "hours.csv.gz").read_bytes()) != gzip.decompress(
            (DATA / "hours.csv.gz").read_bytes()
        ):
            raise ValueError("Market records differ")


def freeze():
    totals = defaultdict(lambda: defaultdict(Decimal))
    seen = set()
    with gzip.open(ROOT / "comparisons/amendment-zone-days.csv.gz", "rt") as stream:
        for row in csv.DictReader(stream):
            day = date.fromisoformat(row["date"])
            key = (row["zone"], float(row["fee"]))
            identity = (key, day, row["policy"])
            if day.year != 2024 or identity in seen:
                raise ValueError("Invalid training date or duplicate simulation")
            seen.add(identity)
            totals[key][row["policy"]] += Decimal(row["net_usd"])
    if len(seen) != 364 * 3 * 4 * 3:
        raise ValueError("Incomplete 2024 selection history")
    return {
        key: max(ORDER, key=lambda rule: amounts[rule])
        for key, amounts in totals.items()
    }


def audit(write=False):
    raw = gzip.decompress((DATA / "hours.csv.gz").read_bytes())
    if (
        hashlib.sha256(raw).hexdigest()
        != json.loads((DATA / "coverage.json").read_text())["uncompressed_sha256"]
    ):
        raise ValueError("New-quarter data hash differs")
    chosen = freeze()
    amendments.setup_worker()
    new = prices(DATA / "hours.csv.gz")
    days = sorted(set.intersection(*(set(rows) for rows in new.values())))
    if len(days) != 89 or any(date.fromordinal(d).year != 2025 for d in days):
        raise ValueError("Invalid out-of-time panel")
    for zone, values in new.items():
        if set(values) != set(days) or set(values) & amendments.records[zone].keys():
            raise ValueError("Market overlap or missing zone")
        amendments.records[zone].update(values)
    buffer = io.StringIO()
    ledger = csv.writer(buffer, lineterminator="\n")
    ledger.writerow(amendments.COLUMNS)
    cases = defaultdict(dict)
    for d in days:
        for row in amendments.settle_day(("2025q1", d)):
            ledger.writerow(row)
            _, day, zone, fee, rule, net, _, _, _, _ = row
            cases[day, zone, fee][rule] = round(float(net), 6)
    path = DATA / "trajectories.csv.gz"
    content = buffer.getvalue().encode()
    if write:
        path.write_bytes(gzip.compress(content, mtime=0))
    elif gzip.decompress(path.read_bytes()) != content:
        raise ValueError("Frozen 2025 trajectories differ")
    panels = {date.fromordinal(d).isoformat(): "2025q1" for d in days}
    resettle(read_market(DATA / "hours.csv.gz"), panels, path)
    return [
        {"date": day, "zone": zone, "fee": fee, "frozen": chosen[zone, fee], **outcome}
        for (day, zone, fee), outcome in sorted(cases.items())
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-cache", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.source_cache:
        recover(args.source_cache)
    result = (
        json.dumps(audit(args.write), separators=(",", ":"), allow_nan=False) + "\n"
    )
    target = ROOT / "showcase/next-quarter.json"
    if args.write:
        target.write_text(result)
    elif result != target.read_text():
        raise ValueError("External-quarter replay differs")


if __name__ == "__main__":
    main()
