# Does a costlier battery need smarter feedback?

On **91 consecutive days in April–June 2025**, retuning the fee-aware controller at $30/MWh of internal energy movement earned $27.44 per simulated zone-day, against $1.32 for carrying out the original $5/MWh plan at the higher cost. Reoptimizing a plain day-ahead plan alone gained $25.46 over its own repriced schedule. The retuned day-ahead plan earned $27.49, slightly more than feedback. The bulk of the gain came from changing the schedule as wear rose.

| Wear per MWh | Repriced $5 feedback | Retuned feedback | Retuned day-ahead | Feedback vs day-ahead W/T/L | Retuned feedback mean on worst 10 dates |
| --- | ---: | ---: | ---: | --- | ---: |
| $5 | $38.29 | $38.29 | $38.42 | 5 / 73 / 13 | −$5.85 |
| $15 | $23.50 | $29.88 | $30.00 | 4 / 76 / 11 | −$4.00 |
| $30 | $1.32 | $27.44 | $27.49 | 0 / 89 / 2 | −$2.48 |

## Matched replay

The original wear sensitivity priced the same actions at different costs. Here the controller solves both the 24-hour nomination and each subsequent replan afresh. It pays $1 for each movement that differs from that wear setting’s nomination. The repriced comparator retains both the $5 nomination and its actual changes. Idle earns zero. At $30, retuned feedback lost money on 7 of 273 zone-days. At $15 it trailed the frozen schedule by $10.19 on average on the **ten worst paired dates**, despite beating it on 78 of 91 dates.

The three zones are WEST, N.Y.C. and LONGIL. A 2023 residual calibration stays fixed. Each decision sees its day-ahead curve and residuals through two hours earlier, including March 31 for the first day. A 1 MWh battery starts and ends half full with 41 state levels, 0.25 MW AC power and 95% one-way efficiency. The audit reconstructs every grid flow, fee and profit independently from states. A separate test changes realized settlement values with the forecast inputs held constant.

Dollar values are per zone-day. First pair observations within dates, averaging across zones, then compare 91 daily differences. The JSON includes every daily difference in date order. Its descriptive resampling ranges use 10,000 draws of 13 whole Tuesday–Monday weeks with replacement, pairing all policies and zones. A single quarter has few independent weather episodes.

All flows settle at hourly real-time prices. These simulated price-taking returns omit capital costs, bid acceptance and market impact. The wear and amendment charges are assumptions. This research exercise provides no market or investment advice.

## Reproduce

Use Python 3.10+ and NumPy (tested with 2.1.3) in a checkout of [battery-dispatch-mpc](https://github.com/limingrui679-design/battery-dispatch-mpc). From this directory run

```sh
python3 -B experiment.py --root /path/to/battery-dispatch-mpc --cache /path/to/nyiso-cache --check
```

The cache is optional and may start empty. [NYISO](https://www.nyiso.com/energy-market-operational-data) provides hourly zonal day-ahead and real-time prices. [sources.json](sources.json) pins the six additional public ZIPs by URL and SHA-256. The script also pins all three decompressed hourly panels and requires 6,552 complete matched zone-hours in Q2. It downloads missing archives, recomputes every scenario and compares the complete JSON. Omit `--check` to regenerate it. No raw market archive is redistributed here.
