"""Translate checked study outputs into public comparison views."""

import json
import math
import sys
from pathlib import Path


def row(name, val, note, ci=None):
    return [name, val, *(ci or [None, None]), note]


def chart(
    label,
    axis,
    unit,
    note,
    question,
    read,
    rows,
    goal=0,
    step=0.1,
    precision=2,
    lower=False,
):
    assert rows and len({r[0] for r in rows}) == len(rows)
    assert all(math.isfinite(r[1]) and (r[2] is None or r[3] >= r[2]) for r in rows)
    return dict(
        id=label.lower().replace(" ", "-"),
        label=label,
        axis=axis,
        unit=unit,
        note=note,
        question=question,
        read=read,
        rows=rows,
        goal=goal,
        step=step,
        precision=precision,
        direction="le" if lower else "ge",
    )


def story(tag, title, lead, source, method, scope, views):
    return dict(
        tag=tag,
        title=title,
        lead=lead,
        source=source,
        method=method,
        scope=scope,
        views=views,
    )


def build(x):
    main = next(t for t in x["scenarios"] if t["fee"] == 1 and t["wear"] == 5)
    a = main["aware_minus_day_ahead"]
    assert a["delta"] > 0 > a["without_best_date"]
    return story(
        "NYISO · 89 dates × 3 zones",
        "Does one day pay for the whole policy?",
        "At a $1 change fee and $5/MWh wear charge, revising the plan adds about ten cents per zone-day. Remove February 3 and the advantage turns into a loss.",
        "New York ISO · historical prices · 2024 training and Q1 2025 evaluation",
        "Select a controller on 2024 dates from the other two zones. Evaluate it in the held-out zone in 2025. Compare fixed dispatch paths hour by hour, charging for revisions and battery wear. The original zone-specific 2023 calibration is retained.",
        "Prices are historical. Dispatch and profits are simulated. Changing wear reprices the recorded actions. A controller that replanned under the new cost could make different trades.",
        [
            chart(
                "Influence",
                "Fee-aware gain over day-ahead",
                "USD per zone-day",
                "Average over three zones. Remove the same calendar date for every zone.",
                "How concentrated is the advantage?",
                "The revision policy beats day-ahead on 20 days, ties on 45 and loses on 24. Its single best day changes the sign of the average.",
                [
                    row("All dates", a["delta"], "89 test dates"),
                    row("Without Feb 3", a["without_best_date"], "88 test dates"),
                    *[
                        row(n, a["by_month"][f"2025-0{m}"], "2025 · all three zones")
                        for m, n in enumerate(["January", "February", "March"], 1)
                    ],
                ],
                0,
                0.01,
                3,
            ),
            chart(
                "Zones",
                "Fee-aware gain by zone",
                "USD per zone-day",
                "Same fee, wear charge and 89 dates in every zone. Positive favours revision.",
                "Does the choice travel?",
                "Day-ahead was selected on the other two zones in each split. In the test quarter, the fee-aware alternative wins on average in the city and west, while Long Island favours day-ahead.",
                [
                    row(n, a["by_zone"][k], "$1 per change · $5/MWh wear")
                    for k, n in [
                        ("LONGIL", "Long Island"),
                        ("N.Y.C.", "New York City"),
                        ("WEST", "West"),
                    ]
                ],
                0,
                0.01,
                3,
            ),
            chart(
                "Wear charges",
                "Incremental value at a $1 change fee",
                "USD per zone-day",
                "Each row keeps the recorded actions fixed and changes only the wear charge.",
                "When does the advantage disappear?",
                "A $15/MWh wear charge reverses the result. A gain over day-ahead can still leave a policy below the value of keeping the battery idle.",
                [
                    row(
                        "$" + str(t["wear"]) + "/MWh",
                        t["aware_minus_day_ahead"]["delta"],
                        f"Fee-aware net USD {t['net']['amendment_aware']:.2f} per zone-day",
                    )
                    for t in x["scenarios"]
                    if t["fee"] == 1
                ],
                0,
                0.01,
                3,
            ),
            chart(
                "Transfer",
                "Net value of the transferred choice",
                "USD per zone-day",
                "Choice fitted on the other two zones. Idle is worth zero.",
                "What did the training period miss?",
                "Higher wear can lead the selection rule to keep the battery idle. Compare that choice with the test-period day-ahead result in the table.",
                [
                    row(
                        "$" + str(t["wear"]) + "/MWh",
                        t["net"]["transfer"],
                        f"Day-ahead USD {t['net']['day_ahead']:.2f}",
                    )
                    for t in x["scenarios"]
                    if t["fee"] == 1
                ],
                0,
                0.5,
                2,
            ),
        ],
    )


HERE = Path(__file__).resolve().parent
MODEL = {
    "name": "Battery Dispatch",
    "key": "battery",
    "ink": "#225b42",
    "pale": "#e2f2e5",
    "bg": "#133e32",
    "accent": "#caf472",
    "headline": "Can one day flip the result?",
    "context": "NYISO prices  /  three zones",
    "cap": "Simulated gain in USD per zone-day",
    "nav": "Battery wear",
    "repo": "https://github.com/limingrui679-design/battery-dispatch-mpc/tree/main/product/validation",
}


def payload():
    base = json.loads((HERE / "results.json").read_text())
    return dict(**MODEL, **build(base))


if __name__ == "__main__":
    data = payload()
    out = HERE / "evidence.json"
    if "--check" in sys.argv:
        if data != json.loads(out.read_text()):
            raise SystemExit("Public view differs from the study")
    else:
        out.write_text(
            json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        )
    print(data["key"], len(data["views"]), "comparisons")
