"""Compare prospective controller selection against the three simulated fixed policies."""

import argparse
import csv
import gzip
import io
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORDER = ("day_ahead", "amendment_aware", "feedback")


def choose(history):
    if len(history) < 7:
        return ORDER[0]
    return max(ORDER, key=lambda p: sum(day[p] for day in history))


def replay(rows):
    by_window = defaultdict(dict)
    for row in rows:
        key = (row["zone"], row["fee"], row["date"], row["panel"])
        if row["policy"] in by_window[key]:
            raise ValueError("duplicate policy settlement")
        by_window[key][row["policy"]] = Decimal(row["net_usd"])
    if len({key[:3] for key in by_window}) != len(by_window):
        raise ValueError("evaluation date also appears in the reference panel")
    history = defaultdict(list)
    out = []
    for (zone, fee, date, panel), payout in sorted(by_window.items()):
        if set(payout) != set(ORDER):
            raise ValueError("incomplete controller panel")
        previous = history[zone, fee]
        if previous and previous[-1][0] >= date:
            raise ValueError("overlapping reference/follow-up dates")
        if panel == "reference96":
            previous.append((date, payout))
            continue
        if panel != "followup":
            raise ValueError("unknown panel")
        picked = choose([day for _, day in previous])
        out.append(
            {
                "date": date,
                "zone": zone,
                "fee": fee,
                "prior_reference_days": len(previous),
                "selected": picked,
                "selected_net_usd": payout[picked],
                "day_ahead_net_usd": payout["day_ahead"],
                "feedback_net_usd": payout["feedback"],
                "fee_aware_net_usd": payout["amendment_aware"],
            }
        )
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    with gzip.open(ROOT / "amendment-zone-days.csv.gz", "rt") as stream:
        rows = replay(csv.DictReader(stream))
    if len(rows) != 268 * 3 * 4:
        raise ValueError("followup count changed")
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    target = ROOT / "prior-controller.csv"
    if args.write:
        target.write_text(buf.getvalue())
    elif target.read_text() != buf.getvalue():
        raise ValueError("historical selection differs")


if __name__ == "__main__":
    main()
