# SPY Options Project Dataset Audit

## File inspected

`data/processed/spy_options_project_dataset.csv`

The dataset is not included in the repository. See [the dataset notes](spy_project_dataset.md) for the columns it needs.

## Audit date/time

2026-05-23 13:10:28 UTC

## Dataset shape

- **Rows:** 44,816
- **Columns:** 12
- **Column list:** `quote_date`, `expiry_date`, `option_type`, `S`, `K`, `T`, `r`, `sigma`, `market_option_price`, `bid`, `ask`, `open_interest`

## Required column check

| Column | Present | dtype | Non-null count |
| --- | --- | --- | --- |
| S | yes | float64 | 44816 |
| K | yes | float64 | 44816 |
| T | yes | float64 | 44816 |
| r | yes | float64 | 44816 |
| sigma | yes | float64 | 44816 |
| market_option_price | yes | float64 | 44816 |

## Missing values (required columns)

| Column | Null count | Null % |
| --- | --- | --- |
| S | 0 | 0.00% |
| K | 0 | 0.00% |
| T | 0 | 0.00% |
| r | 0 | 0.00% |
| sigma | 0 | 0.00% |
| market_option_price | 0 | 0.00% |

## Invalid values

| Check | Row count |
| --- | --- |
| S <= 0 | 0 |
| K <= 0 | 0 |
| T <= 0 | 0 |
| sigma <= 0 | 0 |
| market_option_price < 0 | 0 |
| r missing/non-numeric | 0 |

## Rate / volatility scale heuristics

| Field | Assessment |
| --- | --- |
| `r` | likely decimal (e.g. 0.05 = 5%) |
| `sigma` | likely decimal (e.g. 0.20 = 20%) |

## Numeric summary

| Column | min | mean | median | max | std |
| --- | --- | --- | --- | --- | --- |
| S | 326.54 | 357.675 | 357.78 | 387.68 | 15.5177 |
| K | 235 | 363.614 | 363 | 500 | 36.6682 |
| T | 0.00273973 | 0.393431 | 0.180822 | 2.90137 | 0.521094 |
| r | 0.0003 | 0.000890791 | 0.0009 | 0.0012 | 0.000155593 |
| sigma | 0.0116 | 0.214994 | 0.19 | 2.2437 | 0.100843 |

## Moneyness distribution

| Bucket | All rows | Clean rows |
| --- | --- | --- |
| ITM (S > K) | 19031 | 19031 |
| ATM (|S-K|/K <= 0.02) | 5305 | 5305 |
| OTM (S < K) | 20480 | 20480 |
| invalid | 0 | — |

## Duplicates

- **Duplicate rows (full row match):** 0

## Clean rows

A **clean** row satisfies: S>0, K>0, T>0, sigma>0, market_option_price>=0, r numeric, all required fields non-null.

- **Clean row count:** 44,816 (100.00% of 44,816)
- **Enough for benchmark cases (>= 100 clean rows and ITM/ATM/OTM each > 0 on clean set):** yes

## Date ranges

- `quote_date`: 2020-10-02 to 2021-02-05 (44816 parseable, 0 invalid)
- `expiry_date`: 2020-10-05 to 2023-12-15 (44816 parseable, 0 invalid)
## Option type distribution

| option_type | count |
| --- | --- |
| call | 44816 |
## Market option price summary

| stat | value |
| --- | --- |
| min | 0.01 |
| mean | 17.1629 |
| median | 9.19 |
| max | 122.7 |
| std | 20.0526 |

## Verdict

**READY**

44816 clean rows (100.0%); required columns present; r and sigma scales look like decimals suitable for Black-Scholes / Monte Carlo.

### Recommendation

Use clean rows only for Black-Scholes and Monte Carlo benchmarking. Confirm `r` and `sigma` are decimals (not percentages) before passing to the pricers. If verdict is not READY, re-run `scripts/prepare_spy_project_dataset.py` or fix upstream data before benchmark runs.
