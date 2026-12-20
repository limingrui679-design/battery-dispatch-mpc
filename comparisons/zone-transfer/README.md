# Which calibration travels to a new price zone?

A battery operator moving to a new zone can carry over an existing price model or stick with the day-ahead schedule. The first source zone in the original configuration, WEST, lost $0.18 per zone-day in winter and gained $0.08 in the spring. Removing one date can reverse either sign. The other two calibrations did better on average, but all six paired intervals include zero. No donor earns a general recommendation here.

| Source of 2023 fit | Dec 2025–Feb 2026 gain | 95% block interval | Apr–Jun 2026 gain | 95% block interval |
| --- | ---: | ---: | ---: | ---: |
| WEST | −0.177 | −0.720 to 0.419 | +0.076 | −0.128 to 0.317 |
| N.Y.C. | +0.747 | −0.225 to 2.369 | +0.335 | −0.030 to 0.842 |
| LONGIL | +1.882 | −0.681 to 6.401 | +0.136 | −0.307 to 0.693 |

Values are simulated USD per zone-day relative to the same day-ahead plan settled at observed real-time prices. With WEST the winter difference ranges from −$1.06 in NORTH to +$0.65 in GENESE. After averaging zones within each date, the 91 spring dates include just three wins, nine losses and 79 ties.

## Replay design

Fit residual persistence and clipping in 2023 only, separately in the three original zones. Each donor controls all eight additional NYISO internal zones without fitting to target data. On each date both policies see the target's own day-ahead prices. The controller also sees its two-hour-lagged local price errors. March 31 and November 30 supply lag history only. Each 1 MWh battery pays $15 per MWh of throughput and $1 per amended hour. Reconstruct all 5,792 paths from charge levels and check terminal inventory, power, settlement, fees and wear. The paired baseline is shared across donors.

The 34,752 evaluation hours give 1,448 zone-days on 181 dates. For each season, average paired profits over zones within date before resampling 10,000 sets of circular seven-day blocks with a common draw across donors. The CSV also drops each calendar date in turn. These descriptive intervals reflect weather and price variation within the periods. The zones share one market, and the two calendar blocks cannot identify a seasonal effect. This is a historical price-taking simulation.

[Zone estimates and day-deletion ranges](results.csv) · [Source ZIPs and checksums](sources.json) · [NYISO market data](https://www.nyiso.com/energy-market-operational-data)

## Reproduce from the repository root

```sh
python -m pip install -r requirements.txt
python -m unittest tools.test_zone_transfer
python -m comparisons.zone_transfer
python -m comparisons.zone_transfer --cache .cache/transfer
```

The first replay checks the local extract and all 54 rows offline. The second additionally downloads 16 pinned monthly archives and rebuilds the extract, checking each wall-clock hour for both prices. The extract includes two prior dates for initialization. Use `--write` only when deliberately regenerating evidence.
