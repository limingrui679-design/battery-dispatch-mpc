# When does an updated dispatch plan earn its wear?

On the 288 zone-days, the feedback controller at $5 wear earned an additional $2.29 on the 82 high-error zone-days, $1.10 on the 70 middle-error zone-days and −$0.04 on the 136 low-error zone-days. The figure groups days by their realized forecast error relative to historical thresholds. Operating advice needs a signal available before a trading decision. This study uses the prior published price error and its estimated persistence for that purpose.

Two Long Island dates show how the same rule can help or hurt. They are the extremes of the held-out matched differences at $5 wear.

| Date | First different decision | Net feedback | Net day-ahead |
|---|---|---:|---:|
| 24 Dec 2024 | At 01:00 both had 0.50 MWh. The day-ahead schedule charged to 0.55 MWh at a $106.13 forecast. After updating the forecast to $109.93, feedback stayed at 0.50 MWh. Later hourly decisions also diverged. | $67.22 | −$17.05 |
| 14 Jan 2024 | At midnight the day-ahead plan held 0.50 MWh. The updated signal fell from $69.92 to $62.36, and feedback charged to 0.55 MWh. The subsequent sequence generated lower net value. | $40.29 | $62.89 |

At $5 wear, removing 24 December across all three zones lowers the sample's average feedback gain from $0.90 to $0.24 over the remaining 285 zone-days. This post-evaluation diagnostic illustrates concentration; all selected days remain in the published primary estimate. At $15 wear, West shows a $0.61 decrease while New York City and Long Island show $0.47 and $0.50 increases. At $30 wear the storage model spends many hours idle.

On the same 36 preselected zone-days at $5 wear, feedback gains were $1.33, $1.50 and $1.57 as the energy grid was refined from 0.05 to 0.025 to 0.0125 MWh. Discretization affects the available transitions near the power limit. Using identical dates separates that effect from market variation.

**Operating recommendation.** Keep the day-ahead plan as a comparator when running feedback in parallel. In a prospective trial, time-stamp each incoming price revision and log both proposed actions at the moment of decision. Evaluate net value after wear separately by zone and watch whether gains depend on a handful of volatile days. The archived experiment gives an estimate for that trial and a perfect-information bound on the remaining opportunity.
