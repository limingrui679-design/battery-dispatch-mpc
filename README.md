<h1 align="center">Battery Dispatch MPC</h1>

<p align="center"><a href="https://limingrui679-design.github.io/battery-dispatch-mpc/"><strong>Open the results explorer</strong></a> · <a href="comparisons/README.md">Reference comparison</a> · <a href=".github/workflows/verify.yml">Verification</a></p>

Choose among 268 operating dates, three NYISO zones and four amendment fees to compare hourly schedules and simulated net returns.

![Mean net revenue per zone-day over four amendment fees on 268 follow-up dates.](comparisons/amendment-cost.png)

When a day-ahead electricity price misses the market, should a storage operator change a battery's schedule? This project replays 96 held-out operating dates in three New York price zones. An hourly feedback controller must decide whether the price information available at that moment is worth a change in stored energy. Each policy starts and finishes with 0.5 MWh in the same simulated 1 MWh battery.

At a wear charge of **$5 per MWh of cell-side throughput**, feedback earned **$8.98 per battery-day**, versus **$8.08** for the day-ahead schedule. The paired difference was **+$0.90**, with a date-cluster 95% interval of **−$0.22 to +$2.48**. One December date contributed materially to the mean. At a $30 wear charge, the average gain was about two cents.

![Modeled gain from feedback by realized price-error group and battery wear charge](results/forecast-error-and-wear.png)

The registered panel samples eight trading dates in each calendar month. The additional percentile interval resamples dates within month and moves the three NYISO zones together. Reducing the modeled publication lag from two hours to one increased mean simulated net revenue by $0.986 per zone-day. The month-stratified 95% interval runs from −$0.073 to $1.913. The sign remains uncertain under either resampling scheme. [Calendar-stratified settlement intervals](comparisons/publication-lag.csv)

## What affected the decision

| Wear cost | Fixed threshold | Day-ahead schedule | Hourly feedback | Fully informed upper bound | Feedback gain and 95% interval |
|---:|---:|---:|---:|---:|---:|
| $0 | $3.13 | $16.53 | $17.57 | $30.71 | +$1.04 [−$0.54, +$3.35] |
| $5 | −$2.03 | $8.08 | $8.98 | $20.11 | +$0.90 [−$0.22, +$2.48] |
| $15 | −$4.05 | $4.48 | $4.60 | $12.16 | +$0.12 [−$0.33, +$0.56] |
| $30 | −$3.00 | $1.96 | $1.98 | $7.90 | +$0.02 [−$0.32, +$0.32] |

Values are modeled net dollars per battery-day at 0.25 MW rated power. A fifth policy re-solves the plan every hour using unchanged day-ahead prices. Its cash flows match the original plan across every evaluated case. Price records are observed NYISO settlements. Battery actions, wear expenses and cash flows are simulated. Read the [operator memo](OPERATOR_MEMO.md) for the two Long Island dates with the largest opposing outcomes.

## How late can the price signal arrive?

A controller parameter sets how many hours elapse before a real-time settlement error becomes visible. Four scenarios keep the same 96 NYISO dates, three zones, battery and $5/MWh wear charge. At the two-hour assumption, feedback gained $0.898 per battery-day over day-ahead scheduling. With an eight-hour lag the difference was −$0.017. Relative to two hours, the eight-hour mean difference was −$0.916, with a paired date-bootstrap interval of −$2.492 to +$0.163.

The backtest uses historical prices and simulates the publication delay and battery actions. A midnight test checks which observations the controller can access when the preceding date is absent. [Four-lag comparison](comparisons/publication-lag.csv) · [Backtest](comparisons/publication_lag.py)

## When should an operator keep the day-ahead schedule?

The following experiment adds a fixed cost whenever the battery changes an hourly instruction. Its controller considers the cost of each remaining change before choosing the next move. All three policies settle at the same real-time prices and pay the same fee for actual changes. The two feedback controllers see the same delayed price signal. The comparison uses three zones on **268 additional 2024 dates** reserved from the original 96-date benchmark.

| Policy at $1 per changed hour | Changed hours per zone-day | Mean net dollars per zone-day |
|---|---:|---:|
| Keep the day-ahead schedule | 0.00 | $12.64 |
| Replan using prices alone | 3.91 | $8.96 |
| Replan with the cost of schedule changes | 0.23 | $12.32 |

Pricing each revision recovered **$3.36** relative to price-only feedback (paired 95% interval $2.59 to $3.96). Keeping the day-ahead plan earned a further **$0.32** on average ($0.15 to $0.52). The fee-aware controller and fixed plan tied on 215 of the 268 dates. For ordinary price-only feedback, the historical break-even revision cost was just **$0.059 per changed hour**. The four fee levels are modeled operating scenarios. [Full comparison and reproducibility instructions](comparisons/AMENDMENTS.md) · [Settlement intervals and date counts](comparisons/amendment-summary.csv)

## Run one operating day

```sh
python -m pip install -r requirements.txt
python -m storage_dispatch --date 2024-12-24 --zone LONGIL --policy feedback --wear 5
make verify
make reproduce
```

The command prints the available price signal, latest public forecast error, start and end charge, and subsequent settlement at each hour. `make reproduce` regenerates all 6,120 schedules, 146,880 hourly actions, policy values and comparisons. `make sources` separately retrieves and verifies the 48 publisher archives. Python 3.11 and 3.13 are tested on Linux.

- [Registered experiment](PROTOCOL.md) and [control equations, policy assumptions and timing](METHOD.md)
- [Real market observations and source hashes](data/README.md) · [Evaluation dates and training coefficients](results/design.json)
- [All daily settlements](results/daily.csv) · [Hourly battery paths](results/actions.jsonl.gz) · [Paired comparisons](results/summary.json)
- [Independent integer validator](tools/audit.py) and [engineering acceptance criteria](QUALITY.md)
