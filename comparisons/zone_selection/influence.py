"""Pair a date deletion in reported earnings with a deletion in later decisions."""

import argparse
import csv
import io
from datetime import date

import numpy as np

from comparisons.zone_selection.audit import (
    HERE,
    RULES,
    SCALE,
    calendar,
    read,
    selected,
)


def diagnostics(year, ledger):
    choices = selected(ledger)[:, :, -2:]
    observed = ledger[30:]

    def gain(picks):
        return (
            np.take_along_axis(observed, picks, axis=2) - observed[:, :, :1]
        ) / SCALE

    base = gain(choices)
    for i, t in enumerate(calendar(year)[31:]):
        masked = ledger.copy()
        # A missing observation contributes zero for every policy. Calendar stays fixed.
        masked[30 + i] = 0
        revised = selected(masked)[:, :, -2:]
        changed = revised != choices
        if changed[: i + 2].any() or changed[i + 30 :].any():
            raise ValueError("selection changed outside the information window")
        keep = np.arange(len(base)) != i
        updated = gain(revised)
        for j, name in enumerate(RULES[-2:]):
            yield {
                "date": date.fromordinal(t).isoformat(),
                "rule": name,
                "date_gain": base[i, :, j].mean(),
                "omit_score": base[keep, :, j].mean(),
                "omit_score_and_history": updated[keep, :, j].mean(),
                "later_choices_changed": int(changed[:, :, j].sum()),
            }


def report():
    buf = io.StringIO()
    for year, L in read():
        for r in diagnostics(year, L):
            if not buf.tell():
                w = csv.DictWriter(buf, fieldnames=r.keys(), lineterminator="\n")
                w.writeheader()
            w.writerow(
                {
                    k: f"{v:.6f}" if isinstance(v, np.floating) else v
                    for k, v in r.items()
                }
            )
    return buf.getvalue()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    out = HERE / "influence.csv"
    text = report()
    if p.parse_args().write:
        out.write_text(text)
    if out.read_text() != text:
        raise ValueError("date diagnostics differ")
    print("Verified every date deletion with and without selection feedback.")
