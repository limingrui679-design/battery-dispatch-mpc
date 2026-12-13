"""Generate the public comparison module directly from the verified results."""

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def build(data):
    core = {k: v for k, v in data.items() if k not in ("details", "rows")}
    d = data["details"]
    views = []

    def add(title, caption, rows=None, metric=None, unit=None, digits=None):
        active = rows if rows is not None else data["rows"]
        if len({r[0] for r in active}) != len(active) or len(active) < 2:
            raise ValueError(title)
        for r in active:
            if len(r) == 4 and not r[3][0] <= r[1] <= r[3][1]:
                raise ValueError(r)
        views.append(
            {
                "name": title,
                "note": caption,
                "rows": active,
                "metric": metric or data["metric"],
                "unit": data["unit"] if unit is None else unit,
                "digits": data["digits"] if digits is None else digits,
            }
        )

    tag, teaser, button = (
        "Two winters",
        "At $30/MWh wear, hourly dispatch earned $4.72 per zone-day but lost $28.52 on its worst tenth.",
        "Review winter risk",
    )
    add(
        "Worst tenth",
        "Each winter has 90 dates. Rank the average result across three zones, then average the nine lowest dates separately for each policy.",
    )
    for kind, stat, name in [
        ("all", "hourly_mean", "All dates"),
        ("all", "day_ahead_bottom_tenth", "Day-ahead tail"),
        ("all", "hourly_low", "Worst date"),
        ("spike", "hourly_mean", "Price spikes"),
        ("spike", "difference", "Spike advantage"),
    ]:
        vals = []
        for season, v in d["winters"].items():
            for wear, summary in v["by_wear"].items():
                item = summary[kind]
                vals.append(
                    [
                        f"{season} · ${wear}/MWh",
                        item[stat],
                        f"{item['dates']} dates · {item['hourly_below_idle']} hourly losses · worst {item['worst_day']}",
                    ]
                )
        add(
            name,
            (
                "Spike threshold fixed on training prices. Hourly advantage subtracts the day-ahead plan on identical dates."
                if kind == "spike"
                else "A negative value means staying idle would have done better. Each policy is scored on realized prices after the action."
            ),
            vals,
            name + " (USD per zone-day)",
        )
    core.update(
        {
            "key": "battery",
            "tag": tag,
            "teaser": teaser,
            "action": button,
            "filter": "Measure",
            "code": "https://github.com/limingrui679-design/battery-dispatch-mpc/tree/main/product/validation/extension",
            "views": views,
        }
    )
    return core


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--public", type=Path, default=(HERE / "../../public").resolve()
    )
    a = parser.parse_args()
    src = HERE / "results.json"
    module = build(json.loads(src.read_text(encoding="utf-8")))
    text = (
        "// Generated from product/validation/extension/results.json by views.py.\nexport default "
        + json.dumps(module, ensure_ascii=False, indent=2, allow_nan=False)
        + ";\n"
    )
    js = a.public / "extension.js"
    raw = a.public / "extension.json"
    if a.check:
        if (
            js.read_text(encoding="utf-8") != text
            or raw.read_bytes() != src.read_bytes()
        ):
            raise SystemExit("The public views or the machine-readable results changed")
    else:
        js.write_text(text, encoding="utf-8")
        raw.write_bytes(src.read_bytes())
    print(
        len(module["views"]),
        "public views checked" if a.check else "public views generated",
    )


if __name__ == "__main__":
    main()
