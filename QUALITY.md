# Engineering acceptance

Each item is worth ten internal verification points. The score measures the reproducibility of this implementation.

| Check | Verification |
|---|---|
| Original observations | 48 NYISO monthly archives, byte lengths, CRC and SHA-256 in the source manifest |
| Complete matched local hours | 731 calendar dates, four clock-change exclusions, 52,344 surviving zone-hours |
| Chronology | 2023 calibration, eight preselected 2024 dates per month, previous published price available at t−2 |
| Physical feasibility | Independent reconstruction of 146,880 charge transitions, grid power and terminal energy |
| Baselines and ablation | Fixed rule, day-ahead, unchanged replan, feedback and hindsight across common cases |
| Independent optimality | 12 matched held-out schedules plus a negative-price control checked by mixed integer optimization |
| Leakage intervention | 48 perturbations of future and unpublished settlement prices preserve available decisions |
| Uncertainty | 5,000 paired bootstrap replicates clustered by operating date |
| Robustness | Market and forecast-error breakdowns, four wear charges, three storage grids on matched dates |
| Reproducible handoff | Runnable single-day CLI, archived actions, rebuild of all schedules and verification on two Python versions |
