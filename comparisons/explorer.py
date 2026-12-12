"""Publish compact 24-hour state paths for the three policies on every follow-up date."""

import argparse
import csv
import gzip
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def data():
    days = defaultdict(dict)
    with gzip.open(ROOT / "comparisons/amendment-zone-days.csv.gz", "rt") as stream:
        for row in csv.DictReader(stream):
            if row["panel"] != "followup":
                continue
            key = "/".join(row[k] for k in ("date", "zone", "fee"))
            states = list(map(int, row["states"].split(":")))
            if (
                len(states) != 25
                or states[0] != states[-1]
                or any(not 0 <= s <= 40 for s in states)
            ):
                raise ValueError(key)
            days[key][row["policy"]] = [
                states,
                round(float(row["net_usd"]), 4),
                int(row["amended_hours"]),
            ]
    if len(days) != 268 * 3 * 4 or any(len(v) != 3 for v in days.values()):
        raise ValueError("follow-up date coverage")
    return days


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    output = ROOT / "showcase/days.json"
    content = json.dumps(data(), sort_keys=True, separators=(",", ":")) + "\n"
    if parser.parse_args().write:
        output.write_text(content)
    elif output.read_text() != content:
        raise SystemExit("Displayed battery schedules differ from the replay")
