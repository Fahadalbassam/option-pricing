# SPY Selected Benchmark Cases

## Dataset source

`data/processed/spy_options_project_dataset.csv`

The dataset is not included in the repository. See [the dataset notes](spy_project_dataset.md) for the columns it needs.

## Selection date/time

2026-05-23 13:16:41 UTC

## Clean-row filter

Rows were kept only when:

- `option_type == "call"` (when the column exists)
- `S > 0`, `K > 0`, `T > 0`, `sigma > 0`
- `market_option_price >= 0`
- `r` is numeric and not null
- no nulls in required columns: `S`, `K`, `T`, `r`, `sigma`, `market_option_price`

**Clean rows available:** 44,816

## ITM / ATM / OTM definitions

Calculated per row (ATM checked first):

- `distance_to_money = |S - K| / K`
- `moneyness = S / K`
- **ATM** if `distance_to_money <= 0.02`
- **ITM** if `S > K` and `distance_to_money > 0.02`
- **OTM** if `S < K` and `distance_to_money > 0.02`

## Selected cases (9 total)

Primary demo cases are `SPY_ITM_1`, `SPY_ATM_1`, and `SPY_OTM_1` (`is_primary_demo == True`).

| label | case_type | quote_date | expiry_date | S | K | T | r | sigma | market_option_price | moneyness | distance_to_money |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SPY_ITM_1 | ITM | 2020-11-11 | 2021-01-15 | 356.67 | 323 | 0.178082 | 0.001 | 0.2015 | 36 | 1.10424 | 0.104241 |
| SPY_ITM_2 | ITM | 2020-10-07 | 2020-12-18 | 340.76 | 307 | 0.19726 | 0.001 | 0.2013 | 36.12 | 1.10997 | 0.109967 |
| SPY_ITM_3 | ITM | 2021-01-08 | 2021-03-19 | 381.26 | 349 | 0.191781 | 0.0008 | 0.2035 | 35.67 | 1.09244 | 0.0924355 |
| SPY_ATM_1 | ATM | 2020-11-09 | 2021-01-15 | 354.56 | 359 | 0.183562 | 0.0011 | 0.1636 | 8.24 | 0.987632 | 0.0123677 |
| SPY_ATM_2 | ATM | 2020-12-16 | 2021-02-19 | 370.17 | 375 | 0.178082 | 0.0009 | 0.1617 | 8.24 | 0.98712 | 0.01288 |
| SPY_ATM_3 | ATM | 2020-10-12 | 2020-12-18 | 352.43 | 358 | 0.183562 | 0.001 | 0.1692 | 8.04 | 0.984441 | 0.0155587 |
| SPY_OTM_1 | OTM | 2020-10-14 | 2020-12-18 | 347.93 | 380 | 0.178082 | 0.0012 | 0.1916 | 2.16 | 0.915605 | 0.0843947 |
| SPY_OTM_2 | OTM | 2020-10-13 | 2020-12-18 | 350.13 | 383 | 0.180822 | 0.0011 | 0.1928 | 2.19 | 0.914178 | 0.0858225 |
| SPY_OTM_3 | OTM | 2020-11-10 | 2021-01-15 | 354.04 | 383 | 0.180822 | 0.001 | 0.1752 | 2.17 | 0.924386 | 0.0756136 |

## Why these rows were selected

Selection scores each clean candidate within its bucket and prefers:

- market prices near the bucket median (avoids extreme outliers)
- `sigma` near the dataset median
- moderate time to expiry (`T` between about 0.03 and 1.5 years when possible)
- diverse rows (skips near-duplicates on spot, strike, expiry, and price)

Per-bucket notes:

- **ITM:** picked 3 diverse rows with moderate T and market prices near bucket median (35.97 median)
- **ATM:** picked 3 diverse rows with moderate T and market prices near bucket median (8.175 median)
- **OTM:** picked 3 diverse rows with moderate T and market prices near bucket median (2.16 median)

## How this file is used

- **Repeated benchmark runs:** fixed CSV rows so Black-Scholes and Monte Carlo timings stay comparable across runs
- **Result tables:** readable labels (`SPY_ITM_1`, etc.) tied to real market quotes

## Monte Carlo note

`N` is **not** stored in this CSV. Monte Carlo path count remains an experiment parameter chosen at run time (API request or benchmark driver), not part of the official market dataset.

## Output artifact

`data/processed/spy_selected_benchmark_cases.csv`

Selected counts in this run: ITM=3, ATM=3, OTM=3.
