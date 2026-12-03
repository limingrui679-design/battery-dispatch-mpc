# Reference comparison

The native grid controller and SciPy’s HiGHS mixed-integer solver optimize identical 24-hour realised price paths. Each schedule has the same start/end charge, throughput wear charge, efficiency and integer energy lattice.

[Measured comparison](results.csv) · [Implementation](benchmark.py)

## Result

The two formulations agree within $0.000001 in all 48 checks across three price zones, eight held-out dates and two wear charges. The new table also gives the amount of oracle value still unavailable to the feedback policy in each case.

Compare the attainable hindsight objective, the gap to feedback, and the gain over day-ahead dispatch. A correct optimizer can leave a substantial forecast gap when prices are unknown at dispatch time.

## Reproduce

The dates are taken at a fixed stride from the registered evaluation calendar. The perfect-foresight dollar values describe the simulated battery on real NYISO prices.

Install the reference environment with `python -m pip install -r comparisons/requirements.txt`. From the repository root, run `python -m comparisons.check`. The command recomputes every row of the public comparison.

[Upstream project](https://github.com/scipy/scipy) · [Upstream source snapshot inspected](https://github.com/scipy/scipy/tree/2328d23e1a134e8e9ed52d13977336d5d9aaec9b)

### How late can the price signal arrive?

Rebuild the [published results](publication-lag.csv) from the repository root.

```sh
python -m comparisons.publication_lag
```
