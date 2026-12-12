# A new operating quarter

Replay every complete day of January–March 2025 for WEST, N.Y.C. and LONGIL. Use the original 2023 calibration, two-hour publication lag, initial/terminal charge, efficiency, wear and settlement assumptions. Supply 31 December 2024 for opening-hour history. Exclude clock-change dates without exactly 24 matching hours in every zone and treat a missing previous date as unknown.

For each zone and amendment fee, freeze the controller with the largest total simulated 2024 net revenue across all complete days. Compare its 2025 returns with keeping the day-ahead schedule, hourly feedback and fee-aware control. Use the same prices for every comparison. The primary scenario is a $1 fee per hour changed; also report $0, $0.25 and $2. Each zone-day has equal weight. Summarise all three calendar months, display daily paired differences and report the most adverse day. Fees and battery operations are simulated, market prices are observed.

## Results

Six published NYISO archives supply 6,408 matched zone-hours across 89 complete dates. At $1 per changed hourly instruction, the 2024 winner in each zone was the unchanged day-ahead plan. In 2025 Q1, the frozen choice and fixed day-ahead plan both returned $25.58 per zone-day; fixed fee-aware feedback returned $25.68 and ordinary feedback $21.52. At zero amendment fee, the frozen choice earned $27.37 against $25.58 for day-ahead. These are modeled settlement results. The March clock change removed one 23-hour date.

[Explore the quarter by market, month and fee](https://limingrui679-design.github.io/battery-dispatch-mpc/#new-evidence) · [2025 archive manifest](market-2025q1/sources.json)

Run `python -m comparisons.next_quarter` for the frozen-model replay, or add `--source-cache /tmp/nyiso-q1` to retrieve and verify all six original archives.
