"""Plot fee sensitivity from the published follow-up panel."""

import csv
from pathlib import Path
import matplotlib.pyplot as plt

root = Path(__file__).parent
with (root / "amendment-summary.csv").open() as f:
    rows = [r for r in csv.DictReader(f) if r["panel"] == "followup"]
fig, ax = plt.subplots(figsize=(8, 3.45), layout="constrained")
fig.set_facecolor("#f6f5ed")
ax.set_facecolor("#f6f5ed")
for key, name, color, style in [
    ("day_ahead", "Keep day-ahead", "#62599b", "--"),
    ("feedback", "Hourly feedback", "#ad582c", "-"),
    ("amendment_aware", "Fee-aware", "#16664e", "-"),
]:
    rr = [r for r in rows if r["policy"] == key]
    ax.plot(
        [float(r["fee"]) for r in rr],
        [float(r["mean_net_usd"]) for r in rr],
        style,
        label=name,
        marker="o",
        color=color,
        lw=2.3,
    )
ax.set_title(
    "How the cost of changing an instruction affects net return",
    loc="left",
    weight="bold",
)
ax.set_xlabel("Illustrative fee per changed hour (USD)")
ax.set_ylabel("Net USD per zone-day")
ax.set_xticks([0, 0.25, 1, 2])
ax.spines[["top", "right"]].set_visible(False)
ax.legend(frameon=False, ncol=3, fontsize=9)
ax.grid(axis="y", alpha=0.15)
fig.savefig(root / "amendment-cost.png", dpi=170)
