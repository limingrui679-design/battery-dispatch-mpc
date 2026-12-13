# A positive winter average can conceal a lower tail

At $30/MWh wear, the hourly controller gained $4.72 per zone-day in winter 2025/26. The nine lowest dates averaged **−$28.52**, against −$14.17 in winter 2024/25. The corresponding day-ahead tails were −$25.54 and −$13.65. The January 25, 2026 loss of $111.42 was the largest single daily loss for the hourly controller at this wear rate.

| Winter | Wear | Day-ahead mean | Hourly mean | Bottom nine dates, hourly | Hourly minus day-ahead on spike dates | Bottom tenth of spike dates, hourly |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2024/25 | $5 | $23.66 | $23.81 | −$15.88 | −$2.24 | $39.42 |
| 2024/25 | $15 | $10.03 | $10.75 | −$17.81 | +$3.43 | $12.44 |
| 2024/25 | $30 | $3.15 | $3.11 | −$14.17 | +$0.31 | −$5.54 |
| 2025/26 | $5 | $26.90 | $26.87 | −$12.19 | +$1.10 | $2.31 |
| 2025/26 | $15 | $13.03 | $13.83 | −$12.18 | +$4.97 | −$4.60 |
| 2025/26 | $30 | $5.19 | $4.72 | −$28.52 | −$2.64 | −$72.22 |

## Locked comparison

Pair December 1 through February 28 by calendar day across two winters. For 180 dates in LONGIL, N.Y.C. and WEST, the replay uses 12,960 matched zone-hours. Only the second winter adds fresh dates. The earlier winter bridges the existing 2024 and 2025 Q1 panels. November 30 supplies the initial two delayed observations in each case. The time-change exclusion in the new November file lies outside this window.

Keep the 2023 residual predictor, 41 charge levels, 1 MWh capacity, 0.25 MW limit, 95% one-way efficiency and half-full endpoints. Daily optimization sees the day-ahead curve. Feedback sees only residuals through two hours earlier and pays $1 per movement changed from the nomination. Solve both schedules separately at $5, $15 and $30 per MWh of internal energy movement. Settle grid flows at real-time prices. The checker independently verifies the charge path, fee, throughput and all 3,240 settlements. It changes settlement prices while holding available information fixed to check that dispatch does not react to unseen values.

Average the three zones before ranking dates. A spike requires a daily real-time maximum across zones and hours above the 95th percentile from 363 complete days in 2023 ($351.481/MWh). This retrospective label never enters the predictor. There were 10 and 13 spike dates respectively. Rounding the bottom tenth upward leaves just **one and two** spike dates in the final column. The JSON identifies those small denominators, compares non-spike dates separately, and distinguishes the tail of paired differences from each policy's own tail.

At $30 the hourly advantage changed by −$0.43 between winters. The middle 95% of 10,000 matched circular seven-day block resamples ranged from −$1.15 to +$0.24. All three wear comparisons span zero. Two winters give little evidence for a lasting change in relative performance. Results assume price-taking, a hypothetical amendment fee, no capital costs and full execution. They provide no market advice.

## Reproduce

Use Python 3.10+ and NumPy (tested with 2.1.3). From `product/validation/extension` in [battery-dispatch-mpc](https://github.com/limingrui679-design/battery-dispatch-mpc) run

```sh
python3 -B experiment.py --root ../../.. --cache /path/to/nyiso-cache --check
```

The optional cache may start empty. [sources.json](sources.json) pins eight [NYISO](https://www.nyiso.com/energy-market-operational-data) ZIPs by URL and SHA-256. The checker verifies all three hourly extracts, the dispatch implementation and the previous physical audit. It recomputes the full JSON including both daily series at all wear rates. Omit `--check` to regenerate the results.
