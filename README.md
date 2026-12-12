# Battery Dispatch MPC

Should a storage operator change tomorrow’s nominated schedule when new prices arrive? Replay a 1 MWh battery at three New York price zones with common power, efficiency, wear and terminal-charge assumptions.

[**Explore 268 operating days and their hourly charge paths →**](https://limingrui679-design.github.io/battery-dispatch-mpc/) · [Decision rule](comparisons/AMENDMENTS.md) · [Market data](data/)

![Simulated net revenue at four amendment fees, comparing day-ahead scheduling, ordinary feedback and fee-aware control.](comparisons/amendment-cost.png)

With an illustrative **$1 charge per amended hour**, ordinary feedback earned **$8.96** per zone-day, fee-aware feedback **$12.32**, and keeping the day-ahead schedule **$12.64**. Selecting the controller using strictly earlier dates earned **$12.63**. All four figures use the same 804 follow-up zone-days and observed NYISO settlement prices. [Daily controller choices](comparisons/prior-controller.csv)

<a id="what-affected-the-decision"></a>
<a id="how-late-can-the-price-signal-arrive"></a>
<a id="when-should-an-operator-keep-the-day-ahead-schedule"></a>

| Investigate | Evidence |
| --- | --- |
| How wear costs or delayed prices change schedules | [Full study and original 96-day benchmark](STUDY.md) |
| How much a schedule change costs at each fee | [Zone-day settlements and paired intervals](comparisons/AMENDMENTS.md) |
| Whether an independent optimiser agrees | [Reference comparison](comparisons/README.md) |

## Run one operating day

```sh
python -m storage_dispatch --date 2024-01-03 --zone LONGIL --policy feedback
```

[Reproduce the numerical results](Makefile) · [Operator memo](OPERATOR_MEMO.md) · [Licence](LICENSE)
