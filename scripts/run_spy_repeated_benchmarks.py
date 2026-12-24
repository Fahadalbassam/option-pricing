"""
Run repeated Black-Scholes and Monte Carlo benchmarks on official SPY selected cases.

Reads:  data/processed/spy_selected_benchmark_cases.csv
Writes: data/processed/spy_repeated_benchmark_results.csv
        data/processed/spy_repeated_benchmark_summary.csv
        docs/figures/benchmarks/*.png
        docs/benchmarks/spy_repeated_benchmark_report.md
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
except ImportError as exc:  # pragma: no cover
    print(
        "This script requires pandas and matplotlib. "
        "Install with: pip install pandas matplotlib",
        file=sys.stderr,
    )
    raise SystemExit(1) from exc

from app.black_scholes import black_scholes_call
from app.monte_carlo import monte_carlo_call

CASES_CSV = ROOT / "data" / "processed" / "spy_selected_benchmark_cases.csv"
DETAILED_CSV = ROOT / "data" / "processed" / "spy_repeated_benchmark_results.csv"
SUMMARY_CSV = ROOT / "data" / "processed" / "spy_repeated_benchmark_summary.csv"
FIGURES_DIR = ROOT / "docs" / "figures" / "benchmarks"
REPORT_MD = ROOT / "docs" / "benchmarks" / "spy_repeated_benchmark_report.md"

REQUIRED_CASE_COLUMNS = [
    "label",
    "case_type",
    "is_primary_demo",
    "S",
    "K",
    "T",
    "r",
    "sigma",
    "market_option_price",
]

N_VALUES = [1000, 5000, 10000, 50000, 100000]
REPEATS = 20
BASE_SEED = 20260523

DETAILED_COLUMNS = [
    "label",
    "case_type",
    "is_primary_demo",
    "S",
    "K",
    "T",
    "r",
    "sigma",
    "market_option_price",
    "N",
    "repeat",
    "seed",
    "black_scholes_price",
    "monte_carlo_price",
    "absolute_error_vs_bs",
    "relative_error_vs_bs",
    "market_error_black_scholes",
    "market_error_monte_carlo",
    "black_scholes_runtime_ms",
    "monte_carlo_runtime_ms",
]

SUMMARY_GROUP_COLS = ["label", "case_type", "is_primary_demo", "N"]

GRAPH_FILES = {
    "runtime_vs_N_by_case_type": FIGURES_DIR / "runtime_vs_N_by_case_type.png",
    "absolute_error_vs_N_by_case_type": FIGURES_DIR / "absolute_error_vs_N_by_case_type.png",
    "relative_error_vs_N_by_case_type": FIGURES_DIR / "relative_error_vs_N_by_case_type.png",
    "price_comparison_primary_cases": FIGURES_DIR / "price_comparison_primary_cases.png",
    "runtime_comparison_bs_vs_mc": FIGURES_DIR / "runtime_comparison_bs_vs_mc.png",
}


def compute_seed(case_index: int, n_index: int, repeat_index: int) -> int:
    return BASE_SEED + repeat_index + n_index * 1000 + case_index * 10000


def load_cases() -> pd.DataFrame:
    if not CASES_CSV.is_file():
        raise SystemExit(
            f"Selected cases file not found: {CASES_CSV}\n"
            f"Columns needed: {', '.join(REQUIRED_CASE_COLUMNS)}"
        )

    df = pd.read_csv(CASES_CSV)
    missing = [c for c in REQUIRED_CASE_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns in {CASES_CSV.name}: {missing}")

    for col in ("S", "K", "T", "r", "sigma", "market_option_price"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    if df[REQUIRED_CASE_COLUMNS].isna().any().any():
        raise ValueError("Selected cases contain null values in required numeric columns.")

    df["is_primary_demo"] = df["is_primary_demo"].map(
        lambda x: str(x).strip().lower() in {"true", "1", "yes"}
    )
    return df.reset_index(drop=True)


def run_single(
    row: pd.Series,
    n_value: int,
    repeat_index: int,
    case_index: int,
    n_index: int,
) -> dict[str, object]:
    seed = compute_seed(case_index, n_index, repeat_index)
    s = float(row["S"])
    k = float(row["K"])
    t = float(row["T"])
    r = float(row["r"])
    sigma = float(row["sigma"])
    market = float(row["market_option_price"])

    bs_start = perf_counter()
    bs_price = black_scholes_call(s, k, t, r, sigma)
    bs_runtime_ms = (perf_counter() - bs_start) * 1000.0

    mc_start = perf_counter()
    mc_price = monte_carlo_call(s, k, t, r, sigma, n_value, seed=seed)
    mc_runtime_ms = (perf_counter() - mc_start) * 1000.0

    abs_err = abs(mc_price - bs_price)
    rel_err = abs_err / bs_price if bs_price != 0 else float("nan")

    return {
        "label": row["label"],
        "case_type": row["case_type"],
        "is_primary_demo": bool(row["is_primary_demo"]),
        "S": s,
        "K": k,
        "T": t,
        "r": r,
        "sigma": sigma,
        "market_option_price": market,
        "N": n_value,
        "repeat": repeat_index + 1,
        "seed": seed,
        "black_scholes_price": bs_price,
        "monte_carlo_price": mc_price,
        "absolute_error_vs_bs": abs_err,
        "relative_error_vs_bs": rel_err,
        "market_error_black_scholes": abs(bs_price - market),
        "market_error_monte_carlo": abs(mc_price - market),
        "black_scholes_runtime_ms": bs_runtime_ms,
        "monte_carlo_runtime_ms": mc_runtime_ms,
    }


def build_summary(detailed: pd.DataFrame) -> pd.DataFrame:
    grouped = (
        detailed.groupby(SUMMARY_GROUP_COLS, as_index=False)
        .agg(
            repeats=("repeat", "count"),
            black_scholes_price_mean=("black_scholes_price", "mean"),
            monte_carlo_price_mean=("monte_carlo_price", "mean"),
            monte_carlo_price_std=("monte_carlo_price", "std"),
            absolute_error_vs_bs_mean=("absolute_error_vs_bs", "mean"),
            absolute_error_vs_bs_std=("absolute_error_vs_bs", "std"),
            relative_error_vs_bs_mean=("relative_error_vs_bs", "mean"),
            relative_error_vs_bs_std=("relative_error_vs_bs", "std"),
            market_error_black_scholes_mean=("market_error_black_scholes", "mean"),
            market_error_monte_carlo_mean=("market_error_monte_carlo", "mean"),
            black_scholes_runtime_ms_mean=("black_scholes_runtime_ms", "mean"),
            black_scholes_runtime_ms_std=("black_scholes_runtime_ms", "std"),
            monte_carlo_runtime_ms_mean=("monte_carlo_runtime_ms", "mean"),
            monte_carlo_runtime_ms_std=("monte_carlo_runtime_ms", "std"),
        )
        .sort_values(["label", "N"])
        .reset_index(drop=True)
    )
    return grouped


def plot_runtime_vs_n_by_case_type(summary: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(10, 6))
    for case_type in ("ITM", "ATM", "OTM"):
        subset = (
            summary.loc[summary["case_type"] == case_type]
            .groupby("N", as_index=False)["monte_carlo_runtime_ms_mean"]
            .mean()
            .sort_values("N")
        )
        if subset.empty:
            continue
        ax.plot(
            subset["N"],
            subset["monte_carlo_runtime_ms_mean"],
            marker="o",
            label=case_type,
        )
    ax.set_title("Average Monte Carlo Runtime vs N by Case Type")
    ax.set_xlabel("N")
    ax.set_ylabel("monte_carlo_runtime_ms (mean)")
    ax.set_xscale("log")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(GRAPH_FILES["runtime_vs_N_by_case_type"], dpi=200)
    plt.close(fig)


def plot_error_vs_n_by_case_type(summary: pd.DataFrame, metric: str, title: str, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(10, 6))
    col = f"{metric}_mean"
    for case_type in ("ITM", "ATM", "OTM"):
        subset = (
            summary.loc[summary["case_type"] == case_type]
            .groupby("N", as_index=False)[col]
            .mean()
            .sort_values("N")
        )
        if subset.empty:
            continue
        ax.plot(subset["N"], subset[col], marker="o", label=case_type)
    ax.set_title(title)
    ax.set_xlabel("N")
    ax.set_ylabel(f"{metric} (mean)")
    ax.set_xscale("log")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def plot_price_comparison_primary(summary: pd.DataFrame) -> None:
    primary_labels = ["SPY_ITM_1", "SPY_ATM_1", "SPY_OTM_1"]
    fig, ax = plt.subplots(figsize=(10, 6))
    for label in primary_labels:
        subset = summary.loc[summary["label"] == label].sort_values("N")
        if subset.empty:
            continue
        ax.plot(
            subset["N"],
            subset["black_scholes_price_mean"],
            marker="s",
            linestyle="--",
            label=f"{label} BS",
        )
        ax.plot(
            subset["N"],
            subset["monte_carlo_price_mean"],
            marker="o",
            label=f"{label} MC (mean)",
        )
    ax.set_title("Black-Scholes vs Monte Carlo (Primary Demo Cases)")
    ax.set_xlabel("N")
    ax.set_ylabel("option price")
    ax.set_xscale("log")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(GRAPH_FILES["price_comparison_primary_cases"], dpi=200)
    plt.close(fig)


def plot_runtime_comparison_bs_vs_mc(summary: pd.DataFrame) -> None:
    by_n = (
        summary.groupby("N", as_index=False)[
            ["black_scholes_runtime_ms_mean", "monte_carlo_runtime_ms_mean"]
        ]
        .mean()
        .sort_values("N")
    )
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.plot(
        by_n["N"],
        by_n["black_scholes_runtime_ms_mean"],
        marker="s",
        label="Black-Scholes (mean)",
    )
    ax.plot(
        by_n["N"],
        by_n["monte_carlo_runtime_ms_mean"],
        marker="o",
        label="Monte Carlo (mean)",
    )
    ax.set_title("Average Runtime: Black-Scholes vs Monte Carlo")
    ax.set_xlabel("N")
    ax.set_ylabel("runtime_ms (mean across all cases)")
    ax.set_xscale("log")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(GRAPH_FILES["runtime_comparison_bs_vs_mc"], dpi=200)
    plt.close(fig)


def format_summary_table(summary: pd.DataFrame) -> str:
    display = summary.copy()
    float_cols = [
        c
        for c in display.columns
        if c not in SUMMARY_GROUP_COLS and c != "repeats"
    ]
    for col in float_cols:
        display[col] = display[col].map(lambda x: f"{float(x):.6g}" if pd.notna(x) else "")
    display["is_primary_demo"] = display["is_primary_demo"].map(
        lambda x: "yes" if x else "no"
    )
    headers = list(display.columns)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in display.iterrows():
        lines.append("| " + " | ".join(str(row[h]) for h in headers) + " |")
    return "\n".join(lines)


def write_report(
    run_time: str,
    cases_count: int,
    detailed_count: int,
    summary: pd.DataFrame,
    warnings: list[str],
) -> None:
    graph_list = "\n".join(
        f"- `{path.relative_to(ROOT)}` — {name.replace('_', ' ')}"
        for name, path in GRAPH_FILES.items()
    )
    warning_block = ""
    if warnings:
        warning_block = "\n## Warnings\n\n" + "\n".join(f"- {w}" for w in warnings) + "\n"

    body = f"""# SPY Repeated Benchmark Report

## Input selected-cases CSV

`data/processed/spy_selected_benchmark_cases.csv`

## Benchmark date/time

{run_time}

## Design

| Setting | Value |
| --- | --- |
| Cases | {cases_count} |
| N values | {", ".join(str(n) for n in N_VALUES)} |
| Repeats per case per N | {REPEATS} |
| Detailed rows | {detailed_count} |
| Summary groups (label × N) | {len(summary)} |
| Timing | `time.perf_counter()` (reported in milliseconds) |
| Seed policy | `seed = {BASE_SEED} + repeat_index + n_index * 1000 + case_index * 10000` |

## Output artifacts

- Detailed: `data/processed/spy_repeated_benchmark_results.csv`
- Summary: `data/processed/spy_repeated_benchmark_summary.csv`
- Figures: `docs/figures/benchmarks/`
- This report: `docs/benchmarks/spy_repeated_benchmark_report.md`

## Metrics (short)

| Metric | Definition |
| --- | --- |
| `absolute_error_vs_bs` | `abs(monte_carlo_price - black_scholes_price)` |
| `relative_error_vs_bs` | `absolute_error_vs_bs / black_scholes_price` |
| `market_error_black_scholes` | `abs(black_scholes_price - market_option_price)` |
| `market_error_monte_carlo` | `abs(monte_carlo_price - market_option_price)` |

Black-Scholes is the analytical reference. Market prices are contextual only.

## Summary table (45 grouped rows)

{format_summary_table(summary)}

## Graphs

{graph_list}

## Observations

- **Black-Scholes runtime** should stay nearly flat across N because the analytical formula does not depend on simulation count.
- **Monte Carlo runtime** should increase as N grows because each run simulates more paths.
- **Monte Carlo error vs Black-Scholes** should generally fall as N increases, with small repeat-to-repeat fluctuations from randomness.
- **Same selected cases** were used for every repeat and both algorithms, so comparisons are paired on identical inputs.

{warning_block}"""
    REPORT_MD.parent.mkdir(parents=True, exist_ok=True)
    REPORT_MD.write_text(body, encoding="utf-8")


def generate_graphs(summary: pd.DataFrame) -> None:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    plot_runtime_vs_n_by_case_type(summary)
    plot_error_vs_n_by_case_type(
        summary,
        "absolute_error_vs_bs",
        "Average Absolute Error vs Black-Scholes by Case Type",
        GRAPH_FILES["absolute_error_vs_N_by_case_type"],
    )
    plot_error_vs_n_by_case_type(
        summary,
        "relative_error_vs_bs",
        "Average Relative Error vs Black-Scholes by Case Type",
        GRAPH_FILES["relative_error_vs_N_by_case_type"],
    )
    plot_price_comparison_primary(summary)
    plot_runtime_comparison_bs_vs_mc(summary)


def main() -> int:
    warnings: list[str] = []
    run_time = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    cases = load_cases()
    case_count = len(cases)
    expected_detailed = case_count * len(N_VALUES) * REPEATS

    if case_count != 9:
        warnings.append(f"Expected 9 selected cases, found {case_count}.")

    results: list[dict[str, object]] = []
    for case_index, (_, case_row) in enumerate(cases.iterrows()):
        for n_index, n_value in enumerate(N_VALUES):
            for repeat_index in range(REPEATS):
                results.append(
                    run_single(case_row, n_value, repeat_index, case_index, n_index)
                )

    detailed = pd.DataFrame(results, columns=DETAILED_COLUMNS)
    summary = build_summary(detailed)

    DETAILED_CSV.parent.mkdir(parents=True, exist_ok=True)
    detailed.to_csv(DETAILED_CSV, index=False)
    summary.to_csv(SUMMARY_CSV, index=False)

    generate_graphs(summary)
    write_report(run_time, case_count, len(detailed), summary, warnings)

    print("SPY REPEATED BENCHMARK")
    print("=" * 60)
    print(f"Cases loaded: {case_count}")
    print(f"N values: {N_VALUES}")
    print(f"Repeats: {REPEATS}")
    print(f"Total detailed rows expected: {expected_detailed}")
    print(f"Total detailed rows written: {len(detailed)}")
    print(f"Summary rows written: {len(summary)}")
    print(f"Detailed CSV: {DETAILED_CSV.resolve()}")
    print(f"Summary CSV: {SUMMARY_CSV.resolve()}")
    print(f"Report: {REPORT_MD.resolve()}")
    print("Graph paths:")
    for path in GRAPH_FILES.values():
        print(f"  {path.resolve()}")
    if warnings:
        print("Warnings:")
        for warning in warnings:
            print(f"  - {warning}")
    print("=" * 60)

    return 0 if len(detailed) == expected_detailed else 1


if __name__ == "__main__":
    raise SystemExit(main())
