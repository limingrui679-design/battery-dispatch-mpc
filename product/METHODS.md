# Battery replay engine

Copy only `public/` into the static site and keep the license file alongside the two ES modules. There are no runtime dependencies.

```js
import {replay, sensitivity, days, zones, fees, wears, source} from './battery.js'
const config = {date:'2024-12-24', zone:'LONGIL', fee:1, wear:5, choices:[]}
const first = replay(config)
const second = replay({...config, choices:['revise']})
const final = {...config, choices:Array(24).fill('aware')}
const outcomes = replay(final)
const costs = sensitivity(final)
```

## Time and information

All 453 ISO dates have 24 matched NYISO hours in all three zones. The `reference96` and `followup` groups partition the 364 complete 2024 dates. The `2025q1` group holds 89 later dates. `days`, `zones`, `fees` and `wears` expose the study grids. `fee` and `wear` also accept finite numeric values from 0 through 10,000 for simulation. A scenario outside the archived fee and wear grids has no archived result. `source` gives the commit, input checksums, URLs and battery assumptions.

At the start of hour h, `da` contains all 24 known day-ahead prices. `rt` contains real-time prices through h−2, with null for unpublished values. The opening hours use the previous day's 22:00 and 23:00 observations if available. Missing preceding dates give no price correction. The controller clips the last observed residual at the 2023 training quantiles and applies the trained autoregressive coefficient to the remaining day. Only after the last choice does replay settle all outstanding amounts and set `current` to null.

The arrays in the static source are public historical data. The information limit applies to controller decisions and visible replay output. The program is a teaching simulation, with final archived price revisions used at the assumed delay.

## Moves and settlement

- One manual choice advances one hour. Use `'keep'` for the original nominated movement, `'revise'` for the ordinary feedback move, `'aware'` for fee-aware feedback, or any integer from `current.options`. A positive integer charges 0.025 MWh per step. Choices are evaluated from the manual battery state. A null `current.keep` indicates that keeping the instruction would violate a constraint. Prior choices should reset when the date, zone or policy parameters change.
- `plan` gives all 24 original nominations. `current` includes the next hour, present state of charge, original movement, predicted price, last known residual, forecast to closing, the two recommendations and feasible actions. Each `actions` entry includes the predicted current-hour net in `estimate` and the optimized predicted value through closing in `remaining`.
- `manual`, `fixed`, `ordinary` and `aware` share the same accounting fields. `rows` have one entry per executed hour. `net` and `gross` only count published settlements. A pending row has null `rt`, `net`, `gross` and `cumulative`. `settledCosts` are deducted from net. `runningCosts`, `wearCost` and `feeCost` include all executed instructions. `settled`, `pending` and `amendments` count hours.
- `soc`, `start`, `loss`, `throughput`, `imports`, `exports` and `flow` are MWh. A positive grid flow denotes a sale. For each row, closing charge equals opening charge minus grid flow minus losses. The 1 MWh battery starts and ends at 0.5 MWh. Both conversion efficiencies are 95% and hourly grid power is capped at 0.25 MW.
- `sensitivity(config)` returns the three reference-policy net settlements at the four test fees, through the same published horizon. It ignores the manual strategy. Complete a day to show final results.
- Modeled single-price net equals historical real-time revenue minus wear on internal throughput and a hypothetical fee per changed movement. Fees are illustrative. No actual trading, hardware operation or NYISO tariff is implied.

## Reproduction

Source revision [8db4534](https://github.com/limingrui679-design/battery-dispatch-mpc/tree/8db4534ca0dc1189a2905c216c021bf6fec75366). Keep the research checkout at `.inputs/battery-dispatch-mpc`. The builder reads both market snapshots, checks their SHA-256 digests, recomputes 2023 calibration and embeds the price inputs in `nyiso-data.js`. The two input files together contain 58,752 historical zone-hours, with 32,616 operating hours exposed after calibration.

Run `python3 build.py` with NumPy 2.1.3, then `node test.mjs` with Node 22. The test checks every 2024 and 2025 Q1 archive trajectory, all summary means, energy balance, terminal feasibility, custom moves and delayed publication. It changes every unpublished price at 144 decision times and verifies identical replay outputs. Run `npm test` for the comparison report.

[NYISO day-ahead prices](https://mis.nyiso.com/public/P-2Alist.htm) · [Integrated real-time prices](https://mis.nyiso.com/public/P-4Alist.htm) · [Method and archive coverage](https://github.com/limingrui679-design/battery-dispatch-mpc/blob/8db4534ca0dc1189a2905c216c021bf6fec75366/data/README.md)
