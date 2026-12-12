# Pricing departures from a nominated dispatch schedule

A day-ahead optimizer nominates one signed movement of stored energy for each of 24 hours. A revised instruction incurs an illustrative fixed operational cost for that hour whenever its signed movement differs from the nomination, even by one grid step. Continuing a deviation in a second hour incurs a second fee. The base nomination uses all 24 published day-ahead prices and the existing 1 MWh battery, 0.25 MW grid-side power limit, 0.95 one-way efficiency, 0.025 MWh lattice and $5/MWh cell-side wear charge.

## Design fixed before running this comparison

Compare keeping the nomination, ordinary hourly price feedback, and hourly feedback that includes the fee for **every planned remaining deviation** in its dynamic program. All policies settle at the same historical real-time prices, pay the same fee per actual departure, and finish the day at half charge. The controller sees the same two-hour-delayed residual and uses the same 2023 AR calibration as the existing replay. The primary fee is **$1 per amended hour**; use $0, $0.25 and $2 as sensitivities. These are operational scenarios, not published NYISO tariffs.

Use every complete common 2024 date in WEST, N.Y.C. and LONGIL. Partition dates into the original preselected 96 dates and the disjoint remaining dates. The remaining dates are the primary follow-up panel; the 96 dates connect this experiment to the prior benchmark. No parameters depend on 2024 settlements. For each policy and fee, report mean realized net dollars per zone-day, amended hours, gain over day-ahead and gain over unpriced feedback after charging both the same fee. Report date-level wins/ties/losses against both alternatives (average the three zones first; tolerance 1e-8). Compute a percentile interval for both paired contrasts by resampling whole dates within calendar month, with zones kept together, 2,000 replicates, seed 4261. These intervals preserve calendar mix and contemporaneous zone dependence; they do not model serial dependence across dates. For ordinary feedback, report a break-even fee from total before-fee advantage divided by total departures. This ratio describes the unchanged ordinary feedback rule.

Publish zone-day settlements for both panels. Check the zero-fee identity, feasibility and identical terminal charge, use an independent enumerator for fee-aware choices on small horizons, and recompute selected historical first actions and all summaries from their inputs. Operating decisions and their cash flows are simulated with real market prices.

## Results

All 364 eligible dates appear in exactly one panel. The original 96-date panel and the 268-date follow-up both use the same 2023 calibration. Their policy rankings differ at the primary fee. At $1 per revision the fee-aware controller averaged $0.22 above the original plan on the reference dates (95% interval −$0.15 to $0.86) and $0.32 below it on the additional dates (−$0.52 to −$0.15). At this fee on the additional dates the controller beat the original plan on 9 dates, tied on 215 and lost on 44. Compared with ordinary feedback it won on 242 dates, tied on 6 and lost on 20.

| Dollars per amended hour | Keep nomination | Price-only feedback | Fee-aware feedback | Changed hours, fee-aware |
|---:|---:|---:|---:|---:|
| $0 | $12.64 | $12.87 | $12.87 | 3.91 |
| $0.25 | $12.64 | $11.90 | $12.58 | 1.14 |
| $1 | $12.64 | $8.96 | $12.32 | 0.23 |
| $2 | $12.64 | $5.05 | $12.49 | 0.05 |

Values average 804 zone-days on the 268 additional dates. The fee-aware policy can earn more at the $2 scenario than at $1 because changing the fee changes its decisions. Ordinary feedback's unchanged actions break even at $0.059 per amended hour on the follow-up panel and $0.236 on the reference panel. In these scenarios the original nomination is a useful operating option when the incremental value of the delayed signal is small.

## Reproduce or inspect a decision

```sh
python -m pip install -r requirements.txt
python -m storage_dispatch --date 2024-12-24 --zone LONGIL --policy amendment_aware --wear 5 --amendment-fee 1
make amendments
python -m unittest tools.test_amendments
```

The [summary](amendment-summary.csv) contains 24 rows covering the two panels, four fees and three policies. The [compressed paths](amendment-zone-days.csv.gz) contain 13,104 zone-day/policy/fee settlements; the 25 integers in each `states` field give start charge and each successive end charge in 0.025 MWh units. The [independent settlement check](check_amendments.py) reads original market observations and prices every move, checks calendar membership, and rebuilds every paired comparison. Separate [controller tests](../tools/test_amendments.py) enumerate short feasible trajectories, perturb unpublished prices and re-solve selected real decisions using a second implementation.

The [hourly schedule explorer](https://limingrui679-design.github.io/battery-dispatch-mpc/) opens on the earliest follow-up Long Island date at the primary fee when all three paths differed and ordinary feedback made more changes than fee-aware dispatch. Select any of the 268 dates for the same comparison.

## Choosing tomorrow's controller

For every follow-up day, choose the controller with the highest cumulative net return in the same zone and fee on strictly earlier dates of the original 96-day panel. Require seven earlier dates, use day-ahead otherwise, and break ties in favour of day-ahead, then fee-aware. Compare follow-up net dollars per zone-day with keeping the day-ahead schedule and ordinary feedback. Sweep all four previously fixed fees without tuning the seven-date threshold. This evaluates the choice that could have been made before seeing the day, with historical simulations for all three alternatives.

At the $1 fee, this rule kept the original schedule on 580 of 804 zone-days and selected fee-aware dispatch on 224. Its mean return was $12.63 per zone-day, against $12.64 if every schedule was kept, $12.32 under fixed fee-aware feedback and $8.96 under ordinary feedback. Historical controller selection recovered most of the gap to the simpler fixed schedule. [Chronological decisions at all four fees](prior-controller.csv) · [Selection rule](prior_days.py)
