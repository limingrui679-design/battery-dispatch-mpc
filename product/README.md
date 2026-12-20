# Battery Dispatch MPC · Interactive edition

[Dispatch](https://battery-dispatch.limingrui2.chatgpt.site/#desk)  ·  [Ledger](https://battery-dispatch.limingrui2.chatgpt.site/#ledger)  ·  [Fees & risk](https://battery-dispatch.limingrui2.chatgpt.site/#stress)

Change the next hour of a storage schedule. Compare the settlement after amendment fees and wear.

[![Dispatch · desktop screenshot](screens/desktop.png)](https://battery-dispatch.limingrui2.chatgpt.site/#desk)

## What if seven days of controller results go missing?

[Try a one-day deletion](https://battery-dispatch.limingrui2.chatgpt.site/?view=gaps&season=2025&rule=pooled&length=1&start=14#desk) or [withhold a full week](https://battery-dispatch.limingrui2.chatgpt.site/?view=gaps#desk). Positive bars mean higher simulated profit than keeping the day-ahead bid. The first comparison drops a date range from scoring. The second also withholds those results from the 28-day moving history used for subsequent choices. Market prices and physical actions available to the underlying controllers stay fixed.

In 2025 the pooled rule gained $0.374 per zone-day across eight NYISO zones. Excluding September 10–16 from scoring raises that mean to $0.443. Recomputing the later choices without those scores changes 160 zone decisions and brings the mean to −$0.238. Of 55 overlapping weekly deletions, 13 leave a loss. These windows share most of their observations, so that count measures sensitivity to dates.

[Daily policy profits and methods](https://github.com/limingrui679-design/battery-dispatch-mpc/tree/6d0bc764c50c72a77cbbd4401fce6bbcfd132235/comparisons/zone_selection) · [Python replay](decisions/check.py) · [Independent direct sums](decisions/independent.mjs)

The first implementation subtracts missing intervals from integer prefix sums. The second sums eligible days from scratch. Both keep day D−1 out of selection, leave gaps unfilled and compare on the same remaining calendar. Export a season to see all 61 one-day or 55 seven-day windows, including which one is selected. The 2024–26 replays start fresh each year.

Open **View rows** for the underlying values. **Share view** opens a link with only the study settings. **Export CSV** downloads the visible comparison.

From `product/`, run `python3 decisions/check.py` with Python 3.11+ to verify the public data against the repository. `npm test` runs this check. `npm run test:browser` exercises every setting at mobile and desktop widths, then checks exported rows against the table.

[![Interactive comparison with the starting settings](screens/decisions.png)](https://battery-dispatch.limingrui2.chatgpt.site/?view=gaps#desk)

## Try it

Finish the default LONGIL day on 24 December 2024. The fixed schedule settles at −$17.05, ordinary replanning at $54.22 and fee-aware replanning at $48.23. Try 5 December in Fees & risk and check whether the ordering survives.

The operator sees only the information available at each step. Historical NYISO prices drive hypothetical battery schedules. The fee and wear assumptions determine the simulated net amounts.

<details>
<summary>Mobile view</summary>

<a href="https://battery-dispatch.limingrui2.chatgpt.site/#desk"><img src="screens/mobile.png" alt="Dispatch on a phone" width="315"></a>

</details>

## Architecture

```mermaid
flowchart TD
  A["NYISO day-ahead and real-time prices"] --> B["Choose a feasible storage action"]
  B --> C["Settle revealed prices and charge fees"]
  C --> D["Compare hourly net cash flows"]
  D --> E["Save locally, compare runs or export JSON"]
```

| Component | Responsibility |
| --- | --- |
| [Release manifest](release.json) | Maps each experiment to its research revision and records SHA-256 for every publicly served file. |
| [Engine](public/battery.js) | Runs the calculations used in the experiment. |
| [Screen logic](public/app.js) | Maps input and scenario selections to the results shown on screen. |
| [Browser controls](public/studio.js) | Handles navigation, reset, local run history, comparisons, source links and export. |
| [Interaction tests](exercise.cjs) | Exercises this product’s controls and checks exported values. |

Open the [entry view](https://battery-dispatch.limingrui2.chatgpt.site/#desk) and change one setting. Use **Save** to keep a run in this browser, then **Compare** to inspect a second configuration. **Export report** downloads settings, results and research revisions. The header’s **GitHub** link follows the active experiment.

## Verification

Compare 16,308 simulated trajectories over 391,392 hours with archived settlements for 1,359 zone-days. Another 144 checks exercise manual actions and changes to future prices.

[Algorithm checks](test.mjs) · [Technical notes](METHODS.md) · [Browser checks](browser.cjs) · [GitHub Actions](https://github.com/limingrui679-design/battery-dispatch-mpc/actions/workflows/product.yml)

From the repository root, start the app with the Python standard library. Serve the public directory only.

```sh
python3 -m http.server 8080 --bind 127.0.0.1 --directory product/public
```

Open [the local experiment](http://127.0.0.1:8080/#desk). The static site runs without an application server. For verification use Node.js 22 or later and Chrome in a separate terminal.

```sh
cd product
npm test
npm ci --ignore-scripts --no-audit --no-fund
npm run test:browser
```

`npm test` works offline with the checked-in references. Browser tests launch a temporary loopback server, check five widths from 320 to 1,440 pixels and open each tab in a fresh 414-pixel context. They exercise exports, saved runs and repository links. The [workflow](../.github/workflows/product.yml) runs on pull requests and pushes to `main`. Run `npm run verify:live` after deployment to repeat the browser checks and compare every published file with this snapshot.

## Rebuild the research inputs

The full release is already in [public/](public/). To regenerate research data, run `python3 restore.py` from this directory in a clean working copy. It checks out the revisions below into the ignored `.inputs/` directory, using the local Git object store when possible. Additional repositories or missing revisions require access to GitHub.

- [battery-dispatch-mpc at `8db4534c`](https://github.com/limingrui679-design/battery-dispatch-mpc/tree/8db4534ca0dc1189a2905c216c021bf6fec75366)

Use Python 3.11+ and NumPy 2.1.3. Run `python3 -B build.py` to pack day-ahead and real-time prices with the lagged opening observations.

Review any regenerated data and reference changes before running `npm run record`. Rerun both local checks before publishing the contents of `public/`. The checksum file identifies the release under test. Updating it does not publish a site.

## How to compare runs

Save a baseline in the relevant view, change one input and open **Compare**. Each saved column shows current minus saved for eligible measurements. Percentages use percentage points. A change in the comparison scope suppresses the arithmetic while retaining both observations. The exported JSON includes the reading guide, the relevant input changes and the signed differences.

- **Would the trade still pay after fees?** At the same hour and location, compare the net value with the fixed schedule. Check charge losses and amendment fees before interpreting a price spread.
- **Which hours contributed to the difference?** Compare equal settlement horizons. Trace a change in net value to energy purchases, sales, wear or revision fees. Pending hours carry no realised settlement.
- **When would a revision stop paying?** On one settled day, move the amendment fee and inspect where the fee-aware strategy and fixed plan cross. The prices are historical and both dispatch paths are simulated.

## Does one day pay for the whole policy?

At a $1 change fee and $5/MWh wear charge, revising the plan adds about ten cents per zone-day. Remove February 3 and the advantage turns into a loss.

[Open the comparison](https://battery-dispatch.limingrui2.chatgpt.site/?study=influence) · [Data and method](validation/README.md) · [Recomputed results](validation/results.json)

## Can the battery adapt to a higher wear charge?

At $30/MWh wear, retuning added $26.13 per zone-day over repricing the $5 plan. The simpler day-ahead policy still led by $0.05 on average. Hourly feedback lost on two dates and tied on 89.

On 91 new dates in Q2 2025, solve the day-ahead plan and hourly feedback again at each wear charge. Compare with the original $5/MWh actions repriced at the same charge. Use 2023 calibration, two-hour delayed signals and $1 per changed hour. Settle both at the same real-time prices across three NYISO zones.

This is a 1 MWh price-taking simulation with assumed costs. It excludes capital costs, bid acceptance and market impact. The 13 weeks may not represent other seasons.

[Compare the results](https://battery-dispatch.limingrui2.chatgpt.site/?replica=0.0) · [Reproduce the check](validation/replication/README.md) · [Aggregate results](validation/replication/results.json)

## What did the worst winter dispatch days cost?

At $30/MWh wear, hourly dispatch averaged +$4.72 per zone-day in winter 2025/26. Its worst nine dates averaged −$28.52 versus −$14.17 a year earlier, with a $111.42 loss on January 25.

Pair 90 calendar dates in two December–February winters. Keep the 2023 predictor, two-hour delay and $1 change fee fixed. Solve both policies at each wear rate and average three zones per date. A spike day exceeds the 2023 95th percentile of daily maximum real-time prices.

These simulations settle a price-taking 1 MWh device at historical real-time prices. Spike labels are retrospective. Two winters provide limited independent weather episodes.

[Explore all 6 comparisons](https://battery-dispatch.limingrui2.chatgpt.site/?test=0.0) · [Run the experiment](validation/extension/README.md) · [Inspect the results](validation/extension/results.json)

Run `python3 product/validation/extension/views.py --check` from the repository root with Python 3.11+ to compare every chart with the checked results. Omit `--check` to rebuild the views.

## Checking the published response

Run `npm run verify:live` in this directory. The browser report records both the source SHA-256 and the SHA-256 received over HTTPS for every file. Local checks always require exact bytes. The hosting service can add a script immediately before the final closing body tag of a live HTML page. The checker verifies both surrounding byte ranges and pins the 1,114-byte script template, allowing only its request identifier and timestamp to vary. A changed template, a shifted insertion or any other difference fails verification.
