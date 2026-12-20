# Battery Dispatch MPC

**[Live Demo · Dispatch](https://battery-dispatch.limingrui2.chatgpt.site/#desk)**  ·  [Source](product/public/)  ·  [Architecture & walkthrough](product/README.md)  ·  [Test runs](https://github.com/limingrui679-design/battery-dispatch-mpc/actions/workflows/product.yml)

Change the next hour of a storage schedule. Compare the settlement after amendment fees and wear.

[Remove a week of policy scores](https://battery-dispatch.limingrui2.chatgpt.site/?view=gaps#desk). Pooled selection beats the unchanged bid on the full 2025 sample. With September 10–16 withheld from both scoring and later decisions, it falls behind.

<details>
<summary>Preview on desktop and mobile</summary>

[![Battery Dispatch MPC · Dispatch on desktop](product/screens/desktop.png)](https://battery-dispatch.limingrui2.chatgpt.site/#desk)

[Mobile view](product/screens/mobile.png) · [Reproduce these results](product/README.md#verification)

</details>

Should a storage operator change tomorrow’s nominated schedule when new prices arrive? Replay a 1 MWh battery at three New York price zones with common power, efficiency, wear and terminal-charge assumptions.

[**Explore 268 operating days and their hourly charge paths →**](https://limingrui679-design.github.io/battery-dispatch-mpc/) · [Decision rule](comparisons/AMENDMENTS.md) · [Market data](data/)

![Simulated net revenue at four amendment fees, comparing day-ahead scheduling, ordinary feedback and fee-aware control.](comparisons/amendment-cost.png)

With an illustrative **$1 charge per amended hour**, ordinary feedback earned **$8.96** per zone-day, fee-aware feedback **$12.32**, and keeping the day-ahead schedule **$12.64**. Selecting the controller using strictly earlier dates earned **$12.63**. All four figures use the same 804 follow-up zone-days and observed NYISO settlement prices. [Daily controller choices](comparisons/prior-controller.csv)

<a id="what-affected-the-decision"></a>
<a id="how-late-can-the-price-signal-arrive"></a>
<a id="when-should-an-operator-keep-the-day-ahead-schedule"></a>

| Investigate | Evidence |
| --- | --- |
| Can one quiet day change the next week’s decision? | [Three autumns, 1,464 zone-days and a missing-score test](comparisons/zone_selection/) |
| Can the model travel to eight more price zones? | [Three frozen calibrations, two periods and 5,792 verified dispatch paths](comparisons/zone-transfer/) |
| Does the 2024 winner still win in the next quarter? | [2025 Q1 results across fees and zones](comparisons/NEXT_QUARTER.md) |
| How wear costs or delayed prices change schedules | [Full study and original 96-day benchmark](STUDY.md) |
| How much a schedule change costs at each fee | [Zone-day settlements and paired intervals](comparisons/AMENDMENTS.md) |
| Whether an independent optimiser agrees | [Reference comparison](comparisons/README.md) |

## The following operating quarter

Six published NYISO archives supply 6,408 matched zone-hours across 89 complete dates. At $1 per changed hourly instruction, the 2024 winner in each zone was the unchanged day-ahead plan. In 2025 Q1, the frozen choice and fixed day-ahead plan both returned $25.58 per zone-day; fixed fee-aware feedback returned $25.68 and ordinary feedback $21.52. At zero amendment fee, the frozen choice earned $27.37 against $25.58 for day-ahead. These are modeled settlement results. The March clock change removed one 23-hour date.

[Explore the quarter by market, month and fee](https://limingrui679-design.github.io/battery-dispatch-mpc/#new-evidence) · [Protocol and calculations](comparisons/NEXT_QUARTER.md)

## Run one operating day

```sh
python -m storage_dispatch --date 2024-01-03 --zone LONGIL --policy feedback
```

[Reproduce the numerical results](Makefile) · [Operator memo](OPERATOR_MEMO.md) · [Licence](LICENSE)
