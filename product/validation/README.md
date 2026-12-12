# Does the quarter's gain survive a change in conditions?

At $1 per amended hour and $5 per cell-side MWh, the fee-aware paths earn $0.09878 more per zone-day than the nominated schedule in 2025 Q1. Across 89 days they win 20, tie 45 and lose 24 after averaging zones. Removing February 3, the largest favorable date, changes the average difference to −$0.05919. The same comparison yields −$0.62199 in LONGIL, +$0.30001 in N.Y.C. and +$0.61833 in WEST. Omitting the best date is a post hoc influence diagnostic. The complete panel remains the primary estimate.

When repriced at $15 per MWh of wear, that difference becomes −$0.11470. Selection using the other two zones' 2024 revenue chooses inactivity everywhere, missing the $4.34 mean day-ahead return in Q1. At $30 per MWh the three active policies all average losses and idling avoids them.

## Design and scope

Use the standard library. The repository provides NYISO zonal prices and 16,308 simulated trajectories on 364 complete 2024 dates and 89 complete dates in 2025 Q1. Rebuild all signed imports and exports from 25 charge states per path. Check the 1 MWh battery's 0.25 MW power limit, 95% one-way efficiency, half-full endpoints, amended hours, original settlement and cell throughput. For each of four illustrative per-hour fees, use paths generated for that fee. Reprice wear at $5, $15 and $30 per MWh **without changing those actions**. A controller reoptimized for higher wear could make different trades. The sensitivity measures cost misspecification. It does not estimate a physical degradation curve or market tariff.

For each target zone and fee/wear scenario, select a controller by average settlement on 2024 dates in the other two zones only. Include the fixed option to idle at zero variable revenue and cost. Resolve ties in order of idle, day-ahead, fee-aware, ordinary feedback. Freeze that choice across all Q1 dates. Only this controller selection holds out a zone. Underlying paths inherit the source's zone-specific 2023 calibration and delayed market signals. Results exclude fixed capital costs, ancillary services and market impact. All values are historical simulations.

## Reproduction

Use a local checkout of [limingrui679-design/battery-dispatch-mpc at 2eb5b16a](https://github.com/limingrui679-design/battery-dispatch-mpc/tree/2eb5b16ac9e8a31194c44529b94707042570a1c5) as the input directory. From this study's directory, run the following commands with Python 3.9 or later.

```sh
python3 run.py /path/to/battery-dispatch-mpc --write
python3 run.py /path/to/battery-dispatch-mpc
```

The first command regenerates `results.json` alongside the script. The second checks the calculations against the saved results without writing. The script pins every input with SHA-256. The checkout may be newer if its input bytes match.

### Inspect the published figures

[Open the interactive study](https://battery-dispatch.limingrui2.chatgpt.site/?study=influence). The target control changes the decision threshold on a fixed comparison. The values in the table and downloaded chart use the same rows. From this directory, run `python3 figures.py --check` to compare computed results with the published panels. Run `node cover.mjs preview.png` with Chrome installed after installing the product’s pinned Playwright dependency to render the social preview. The readout uses the same numeric data as the study. The main experiment retains its own settings when the study closes.
