# Can a dispatch rule survive a missing day?

**A day with zero realized advantage can still decide the next week's return.** On 15 September 2025 both selectors earned the same as the day-ahead schedule. Excluding that date from the pooled score leaves a gain of $0.381 per zone-day. Also withholding that day's controller results from future selection changes 160 later zone choices and turns the gain into a loss of $0.233.

The largest realized gain came a week later. On 22 September the local selector gained $35.45 per zone. With that day removed, its mean drops from +$0.549 to −$0.033 even when subsequent selections are recomputed. A case for changing schedules on the strength of the 2025 average depends on both dates.

## Same operating months, three years

Simulated net gain in dollars per zone-day versus leaving the day-ahead bid unchanged. Brackets show descriptive 95% calendar-block intervals. Each row covers 61 dates across eight zones.

| September and October | Select separately in each zone | Select once for all zones | Pooled less local | Local wins / ties / losses by date |
| --- | ---: | ---: | ---: | ---: |
| 2024 | 0.000 [0, 0] | 0.000 [0, 0] | 0.000 | 0 / 61 / 0 |
| 2025 | +0.549 [−0.070, +1.735] | +0.374 [−0.474, +1.692] | −0.174 | 2 / 55 / 4 |
| 2026 | 0.000 [0, 0] | −0.114 [−0.373, +0.030] | −0.114 | 0 / 61 / 0 |

A zero can reflect two different controllers taking the same actions. In 2026 local selection chose a feedback rule on 140 of 488 zone-days and still matched the bid on every date. Pooling gained on one date and lost on two. The data support keeping the bid as the fallback.

[All rules and zones](comparison.csv) · [366 date deletions](influence.csv) · [Daily policy profits](profit.csv.gz) · [Source archive hashes](sources.json)

## Choosing before settlement

1. Keep the WEST, N.Y.C. and LONGIL fits from 2023. For each target zone simulate these three feedback rules and the unchanged bid on the same prices. Use the [transfer study](../zone-transfer/) assumptions of 1 MWh, $15 per MWh of throughput, $1 per amended hour and a two-hour lag for intraday feedback. Verify each path's charge, power and cash flow.
2. Choose once before day D. Sum each policy's simulated profit for the 28 days D−29 through D−2, separately by zone or across all zones. In a tie prefer the bid, then the listed donor order. The one-day gap keeps D−1 out of selection. The score assumes access to prices for replaying all four policies, including unchosen ones. No controller switching cost is assumed.
3. Start each year fresh. August 1 supplies lag history and the next 30 days initialise selection. For the following 61 days compare the chosen profit with the same zone's bid. Average across zones first, then resample dates in 10,000 draws of circular seven-day blocks per year using paired indices. Intervals condition on the realised policy paths. A run of ties provides no estimate of future tail risk.
4. Omit each scoring date from both sides. First leave later choices unchanged. Then remove that date's profit vector from subsequent selection windows without shifting the calendar. Preserve the physical market prices and hourly signals. Count changes only in the next eligible 28 decisions. This isolates loss of a daily score from loss of the underlying hourly feed.

The [NYISO day-ahead](https://oasis.nyiso.com/DAM_LBMP_ZONE) and [hourly real-time](https://oasis.nyiso.com/RT_TW_LBMP_ZONE) files contain 52,992 matched zone-hours. The retrieved July 2026 real-time archive started on July 19, so August supplies the complete warm-up in all three years. The 8,736 paths include warm-up. Only 1,464 zone-days enter the comparison. These archived prices can reflect corrections. A price-taking replay cannot measure live execution or release latency.

## Reproduce from the repository root

```sh
python -m pip install -r requirements.txt
python -m unittest tools.test_zone_selection
python -m comparisons.zone_selection.market
python -m comparisons.zone_selection.audit
python -m comparisons.zone_selection.influence
```

The market command reconstructs all settlements offline. Add `--cache .cache/autumn` to verify the 18 monthly archives and reproduce the hourly extract. The selector uses the stored profit ledger at seven decimal places. All three checks run in the reference workflow.
