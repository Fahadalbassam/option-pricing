# European Call Option Pricing

A web app that prices European call options in two ways and compares them:

- **Black-Scholes**, an exact formula
- **Monte Carlo**, a simulation that averages many random outcomes

You enter the inputs, run one method or both, and see the prices, the runtimes and the difference between them.

![The app comparing Black-Scholes and Monte Carlo prices](docs/screenshots/compare.png)

| Results with 100,000 simulations | Monte Carlo error as simulations increase |
|---|---|
| ![Results panel for an in-the-money option](docs/screenshots/results.png) | ![Average Monte Carlo error against the number of simulations](docs/figures/benchmarks/absolute_error_vs_N_by_case_type.png) |

## Features

- Price a call option with Black-Scholes, Monte Carlo, or both side by side
- Set the number of simulations, and a seed if you want the same result every time
- Three example cases that fill in the form
- Input checks in the browser and in the API
- Scripts that prepare market data (not included) and run repeated benchmarks

## Stack

- **Frontend:** Next.js 15, React 19, TypeScript
- **Backend:** Python, FastAPI, NumPy, SciPy
- **Tests:** pytest
- **Data and plots:** pandas, Matplotlib

## How to run

You need Python 3.11 or newer and Node.js 20 or newer. The commands below are for PowerShell.

**1. Start the backend**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API runs at `http://127.0.0.1:8000`, with interactive docs at `http://127.0.0.1:8000/docs`.

**2. Start the frontend in a second terminal**

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

If the backend runs somewhere else, copy `frontend/.env.example` to `frontend/.env.local` and change `BACKEND_API_BASE_URL`.

## Tests

From `backend/`, with the virtual environment active:

```powershell
pytest
```

There are 6 API tests. They cover the health check, the three pricing endpoints and two cases with invalid input.

## API

| Method | Path | What it does |
|---|---|---|
| `GET` | `/health` | Checks that the API is running |
| `POST` | `/price/black-scholes` | Returns the Black-Scholes price |
| `POST` | `/price/monte-carlo` | Returns the Monte Carlo price |
| `POST` | `/price/compare` | Returns both prices and the difference |

| Input | Meaning |
|---|---|
| `S` | Current stock price |
| `K` | Strike price |
| `T` | Time to maturity in years |
| `r` | Risk-free rate as a decimal |
| `sigma` | Volatility as a decimal |
| `N` | Number of simulations (Monte Carlo and compare) |
| `seed` | Optional random seed (Monte Carlo and compare) |

See the [API reference](docs/api_contract.md) and [example requests](docs/example_test_cases.md).

## Benchmark results

The benchmark uses 9 SPY call options: 3 in the money, 3 at the money and 3 out of the money. Each one ran 20 times at each number of simulations, for 900 runs in total. The table shows the averages.

| Simulations | Average error (USD) | Monte Carlo runtime |
|---:|---:|---:|
| 1,000 | 0.423 | 0.09 ms |
| 5,000 | 0.188 | 0.17 ms |
| 10,000 | 0.118 | 0.26 ms |
| 50,000 | 0.059 | 1.10 ms |
| 100,000 | 0.039 | 3.44 ms |

Black-Scholes took about 0.2 ms each time. It does the same work for every option, so it is the better choice for a standard European call. Monte Carlo time and memory grow with the number of simulations, but the method can also be used for options that have no exact formula.

Error is measured against the Black-Scholes price, not the market price. Runtimes depend on the computer.

The [full report](docs/benchmarks/spy_repeated_benchmark_report.md) has the results for every option.

## Data and benchmark scripts

**The market data file is not included in this repository.** The app and the tests run without it.

The benchmark options were picked from 44,816 SPY call option quotes from October 2020 to February 2021. The 9 selected options and all benchmark results are included. The risk-free rate is the [3-month Treasury rate from FRED](https://fred.stlouisfed.org/series/DGS3MO).

To run the benchmark again on the 9 options, use the main folder with the backend virtual environment active:

```powershell
pip install pandas matplotlib
python scripts/run_spy_repeated_benchmarks.py
```

To prepare the dataset yourself, add a CSV file at `data/milestone/option_SPY_dataset_combined.csv` with these columns:

`dt`, `expr`, `underlying`, `strike`, `daysToExpiration`, `iv`, `mark`, `bid`, `ask`, `openInterest`

Then run:

```powershell
python scripts/prepare_spy_project_dataset.py
python scripts/audit_spy_dataset.py
python scripts/select_spy_benchmark_cases.py
```

The last script replaces the 9 selected options with new ones from your file.

For a shorter benchmark with fixed inputs, run `python -m app.benchmark` from `backend/`.

## Folders

```
backend/
  app/            API, pricing methods and short benchmark
  tests/          API tests
frontend/
  src/app/        Page, styles and routes that call the backend
  src/components/ Form and results
  src/lib/        Types, input checks and API calls
data/
  raw/            Treasury rates
  processed/      Selected options and benchmark results
docs/             API reference, data notes, plots and screenshots
scripts/          Data preparation and benchmarks
```

## Limits

- It prices European call options only, not puts or American options.
- Both methods use the Black-Scholes assumptions, such as constant volatility and no dividends.
- It is a university project, not a trading tool.

## Credits

University team project for Algorithm Analysis and Design (CSC 301) at Imam Abdulrahman Bin Faisal University.

- **Fahad AlBassam:** project lead, backend API, Black-Scholes pricing, tests, SPY data and benchmark scripts, and integration
- **Rayan:** frontend
- **Obai:** Monte Carlo pricing and the short benchmark
- **Nawaf** and **Alwaleed:** team members
