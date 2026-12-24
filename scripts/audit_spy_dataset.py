"""
Audit spy_options_project_dataset.csv for Black-Scholes / Monte Carlo benchmarking.

Read-only: does not modify the dataset or backend algorithm files.
Writes: docs/data/spy_dataset_audit.md
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import pandas as pd
except ImportError as exc:  # pragma: no cover
    print(
        "This script requires pandas. Install with: pip install pandas",
        file=sys.stderr,
    )
    raise SystemExit(1) from exc


ROOT = Path(__file__).resolve().parent.parent
REQUIRED_COLUMNS = ["S", "K", "T", "r", "sigma", "market_option_price"]
NUMERIC_SUMMARY_COLUMNS = ["S", "K", "T", "r", "sigma"]
DATE_COLUMN_CANDIDATES = ["quote_date", "expiry_date", "date", "dt", "expr"]
OPTION_TYPE_CANDIDATES = ["option_type", "optionType", "type"]
MIN_CLEAN_ROWS_FOR_BENCHMARK = 100
MIN_CLEAN_FRACTION_FOR_READY = 0.90
MIN_CLEAN_FRACTION_WITH_WARNINGS = 0.50

SEARCH_PATHS = [
    ROOT / "data" / "processed" / "spy_options_project_dataset.csv",
    ROOT / "spy_options_project_dataset.csv",
    ROOT / "backend" / "app" / "spy_options_project_dataset.csv",
]

OUTPUT_MD = ROOT / "docs" / "data" / "spy_dataset_audit.md"


def locate_dataset() -> Path | None:
    for path in SEARCH_PATHS:
        if path.is_file():
            return path.resolve()
    matches = sorted(ROOT.rglob("spy_options_project_dataset.csv"))
    if matches:
        return matches[0].resolve()
    return None


def detect_scale(series: pd.Series, kind: str) -> str:
    """Return 'decimal', 'percentage', or 'ambiguous' for r or sigma."""
    numeric = pd.to_numeric(series, errors="coerce").dropna()
    if numeric.empty:
        return "ambiguous (no numeric values)"

    median = float(numeric.median())
    p90 = float(numeric.quantile(0.9))
    mx = float(numeric.max())

    if kind == "r":
        if median > 0.15 or mx > 1.0 or (median > 0.05 and p90 > 0.5):
            return "likely percentage (e.g. 5 = 5%)"
        if median <= 0.15 and mx <= 1.0:
            return "likely decimal (e.g. 0.05 = 5%)"
        return "ambiguous"

    # sigma
    if median > 1.0 or mx > 3.0 or (median > 0.5 and p90 > 2.0):
        return "likely percentage (e.g. 20 = 20%)"
    if median <= 1.0 and mx <= 3.0:
        return "likely decimal (e.g. 0.20 = 20%)"
    return "ambiguous"


def moneyness_bucket(s: float, k: float) -> str:
    if pd.isna(s) or pd.isna(k) or k <= 0:
        return "invalid"
    if s > k:
        return "ITM"
    if abs(s - k) / k <= 0.02:
        return "ATM"
    if s < k:
        return "OTM"
    return "ATM"


def compute_verdict(
    dataset_path: Path | None,
    missing_required: list[str],
    clean_count: int,
    total_rows: int,
    invalid_issue_count: int,
    r_scale: str,
    sigma_scale: str,
) -> tuple[str, str]:
    if dataset_path is None:
        return (
            "NOT READY",
            "Dataset file was not found at expected locations.",
        )

    if missing_required:
        return (
            "NOT READY",
            f"Missing required columns: {', '.join(missing_required)}.",
        )

    if total_rows == 0:
        return ("NOT READY", "Dataset has zero rows.")

    clean_fraction = clean_count / total_rows if total_rows else 0.0

    if clean_count == 0:
        return ("NOT READY", "No clean rows pass validation filters.")

    if clean_count < MIN_CLEAN_ROWS_FOR_BENCHMARK or clean_fraction < MIN_CLEAN_FRACTION_WITH_WARNINGS:
        return (
            "NOT READY",
            f"Only {clean_count} clean rows ({clean_fraction:.1%} of {total_rows}); "
            f"need at least {MIN_CLEAN_ROWS_FOR_BENCHMARK} clean rows and "
            f"{MIN_CLEAN_FRACTION_WITH_WARNINGS:.0%} of rows clean for benchmarking.",
        )

    warnings: list[str] = []
    if clean_fraction < MIN_CLEAN_FRACTION_FOR_READY:
        warnings.append(
            f"clean row fraction {clean_fraction:.1%} is below {MIN_CLEAN_FRACTION_FOR_READY:.0%}"
        )
    if invalid_issue_count > 0:
        warnings.append(f"{invalid_issue_count} rows fail one or more validity checks")
    if "percentage" in r_scale:
        warnings.append(f"risk-free rate r {r_scale}")
    if "percentage" in sigma_scale:
        warnings.append(f"volatility sigma {sigma_scale}")
    if "ambiguous" in r_scale:
        warnings.append(f"risk-free rate scale {r_scale}")
    if "ambiguous" in sigma_scale:
        warnings.append(f"volatility scale {sigma_scale}")

    if warnings:
        return (
            "READY WITH MINOR WARNINGS",
            "; ".join(warnings) + ". Dataset is usable after filtering to clean rows.",
        )

    return (
        "READY",
        f"{clean_count} clean rows ({clean_fraction:.1%}); required columns present; "
        "r and sigma scales look like decimals suitable for Black-Scholes / Monte Carlo.",
    )


def format_markdown_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def main() -> int:
    dataset_path = locate_dataset()
    audit_time = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    if dataset_path is None:
        print(
            f"Dataset not found: {SEARCH_PATHS[0]}\n"
            "It is not included in this repository. Add the options file and run "
            "scripts/prepare_spy_project_dataset.py first.\n"
            f"Columns needed: {', '.join(REQUIRED_COLUMNS)}",
            file=sys.stderr,
        )
        return 1

    df = pd.read_csv(dataset_path)
    total_rows, total_cols = df.shape

    missing_required = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    present_required = [c for c in REQUIRED_COLUMNS if c in df.columns]

    for col in present_required:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    null_counts = {col: int(df[col].isna().sum()) for col in present_required}

    invalid = {
        "S <= 0": int((df["S"] <= 0).sum()) if "S" in df.columns else 0,
        "K <= 0": int((df["K"] <= 0).sum()) if "K" in df.columns else 0,
        "T <= 0": int((df["T"] <= 0).sum()) if "T" in df.columns else 0,
        "sigma <= 0": int((df["sigma"] <= 0).sum()) if "sigma" in df.columns else 0,
        "market_option_price < 0": int((df["market_option_price"] < 0).sum())
        if "market_option_price" in df.columns
        else 0,
        "r missing/non-numeric": int(df["r"].isna().sum()) if "r" in df.columns else total_rows,
    }

    invalid_issue_count = sum(invalid.values())

    clean_mask = pd.Series(True, index=df.index)
    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            clean_mask &= False
        else:
            clean_mask &= df[col].notna()
    if all(c in df.columns for c in ["S", "K", "T", "sigma"]):
        clean_mask &= (df["S"] > 0) & (df["K"] > 0) & (df["T"] > 0) & (df["sigma"] > 0)
    if "market_option_price" in df.columns:
        clean_mask &= df["market_option_price"] >= 0
    if "r" in df.columns:
        clean_mask &= df["r"].notna()

    clean_count = int(clean_mask.sum())
    duplicate_rows = int(df.duplicated().sum())

    r_scale = detect_scale(df["r"], "r") if "r" in df.columns else "n/a"
    sigma_scale = detect_scale(df["sigma"], "sigma") if "sigma" in df.columns else "n/a"

    date_cols = [c for c in DATE_COLUMN_CANDIDATES if c in df.columns]
    date_range_lines: list[str] = []
    for col in date_cols:
        parsed = pd.to_datetime(df[col], errors="coerce")
        valid = parsed.dropna()
        if valid.empty:
            date_range_lines.append(f"- `{col}`: no parseable dates")
        else:
            date_range_lines.append(
                f"- `{col}`: {valid.min().date()} to {valid.max().date()} "
                f"({len(valid)} parseable, {parsed.isna().sum()} invalid)"
            )

    option_col = next((c for c in OPTION_TYPE_CANDIDATES if c in df.columns), None)
    option_dist: dict[str, int] = {}
    if option_col:
        option_dist = df[option_col].astype(str).value_counts().to_dict()

    market_summary: dict[str, float] = {}
    if "market_option_price" in df.columns:
        mp = pd.to_numeric(df["market_option_price"], errors="coerce").dropna()
        if not mp.empty:
            market_summary = {
                "min": float(mp.min()),
                "mean": float(mp.mean()),
                "median": float(mp.median()),
                "max": float(mp.max()),
                "std": float(mp.std()),
            }

    numeric_summary_rows: list[list[str]] = []
    for col in NUMERIC_SUMMARY_COLUMNS:
        if col not in df.columns:
            continue
        s = pd.to_numeric(df[col], errors="coerce").dropna()
        if s.empty:
            numeric_summary_rows.append([col, "—", "—", "—", "—", "—"])
        else:
            numeric_summary_rows.append(
                [
                    col,
                    f"{s.min():.6g}",
                    f"{s.mean():.6g}",
                    f"{s.median():.6g}",
                    f"{s.max():.6g}",
                    f"{s.std():.6g}",
                ]
            )

    moneyness_counts = {"ITM": 0, "ATM": 0, "OTM": 0, "invalid": 0}
    if "S" in df.columns and "K" in df.columns:
        for s_val, k_val in zip(df["S"], df["K"]):
            bucket = moneyness_bucket(s_val, k_val)
            moneyness_counts[bucket] = moneyness_counts.get(bucket, 0) + 1

    clean_moneyness = {"ITM": 0, "ATM": 0, "OTM": 0}
    if "S" in df.columns and "K" in df.columns:
        clean_df = df.loc[clean_mask, ["S", "K"]]
        for s_val, k_val in zip(clean_df["S"], clean_df["K"]):
            bucket = moneyness_bucket(s_val, k_val)
            if bucket in clean_moneyness:
                clean_moneyness[bucket] += 1

    benchmark_ok = clean_count >= MIN_CLEAN_ROWS_FOR_BENCHMARK and all(
        clean_moneyness.get(k, 0) > 0 for k in ("ITM", "ATM", "OTM")
    )

    verdict, explanation = compute_verdict(
        dataset_path,
        missing_required,
        clean_count,
        total_rows,
        invalid_issue_count,
        r_scale,
        sigma_scale,
    )

    required_table = format_markdown_table(
        ["Column", "Present", "dtype", "Non-null count"],
        [
            [
                col,
                "yes" if col in df.columns else "no",
                str(df[col].dtype) if col in df.columns else "—",
                str(int(df[col].notna().sum())) if col in df.columns else "0",
            ]
            for col in REQUIRED_COLUMNS
        ],
    )

    missing_table = format_markdown_table(
        ["Column", "Null count", "Null %"],
        [
            [
                col,
                str(null_counts.get(col, total_rows)),
                f"{(null_counts.get(col, total_rows) / total_rows * 100):.2f}%"
                if total_rows
                else "—",
            ]
            for col in REQUIRED_COLUMNS
            if col in df.columns
        ],
    )

    invalid_table = format_markdown_table(
        ["Check", "Row count"],
        [[k, str(v)] for k, v in invalid.items()],
    )

    numeric_table = format_markdown_table(
        ["Column", "min", "mean", "median", "max", "std"],
        numeric_summary_rows,
    )

    moneyness_table = format_markdown_table(
        ["Bucket", "All rows", "Clean rows"],
        [
            ["ITM (S > K)", str(moneyness_counts.get("ITM", 0)), str(clean_moneyness.get("ITM", 0))],
            ["ATM (|S-K|/K <= 0.02)", str(moneyness_counts.get("ATM", 0)), str(clean_moneyness.get("ATM", 0))],
            ["OTM (S < K)", str(moneyness_counts.get("OTM", 0)), str(clean_moneyness.get("OTM", 0))],
            ["invalid", str(moneyness_counts.get("invalid", 0)), "—"],
        ],
    )

    optional_sections = []
    if date_range_lines:
        optional_sections.append("## Date ranges\n\n" + "\n".join(date_range_lines))
    if option_dist:
        opt_rows = [[k, str(v)] for k, v in sorted(option_dist.items(), key=lambda x: (-x[1], x[0]))]
        optional_sections.append(
            "## Option type distribution\n\n"
            + format_markdown_table(["option_type", "count"], opt_rows)
        )
    if market_summary:
        optional_sections.append(
            "## Market option price summary\n\n"
            + format_markdown_table(
                ["stat", "value"],
                [[k, f"{v:.6g}"] for k, v in market_summary.items()],
            )
        )

    md_body = f"""# SPY Options Project Dataset Audit

## File inspected

`{dataset_path.relative_to(ROOT.resolve()).as_posix()}`

The dataset is not included in the repository. See [the dataset notes](spy_project_dataset.md) for the columns it needs.

## Audit date/time

{audit_time}

## Dataset shape

- **Rows:** {total_rows:,}
- **Columns:** {total_cols}
- **Column list:** {", ".join(f"`{c}`" for c in df.columns)}

## Required column check

{required_table}

## Missing values (required columns)

{missing_table}

## Invalid values

{invalid_table}

## Rate / volatility scale heuristics

| Field | Assessment |
| --- | --- |
| `r` | {r_scale} |
| `sigma` | {sigma_scale} |

## Numeric summary

{numeric_table}

## Moneyness distribution

{moneyness_table}

## Duplicates

- **Duplicate rows (full row match):** {duplicate_rows:,}

## Clean rows

A **clean** row satisfies: S>0, K>0, T>0, sigma>0, market_option_price>=0, r numeric, all required fields non-null.

- **Clean row count:** {clean_count:,} ({clean_count / total_rows * 100:.2f}% of {total_rows:,})
- **Enough for benchmark cases (>= {MIN_CLEAN_ROWS_FOR_BENCHMARK} clean rows and ITM/ATM/OTM each > 0 on clean set):** {"yes" if benchmark_ok else "no"}

{chr(10).join(optional_sections)}

## Verdict

**{verdict}**

{explanation}

### Recommendation

Use clean rows only for Black-Scholes and Monte Carlo benchmarking. Confirm `r` and `sigma` are decimals (not percentages) before passing to the pricers. If verdict is not READY, re-run `scripts/prepare_spy_project_dataset.py` or fix upstream data before benchmark runs.
"""

    OUTPUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_MD.write_text(md_body, encoding="utf-8")

    # Terminal summary
    print("SPY OPTIONS DATASET AUDIT")
    print("=" * 60)
    print(f"Dataset path: {dataset_path}")
    print(f"Shape: {total_rows:,} rows x {total_cols} columns")
    print(f"Columns: {', '.join(df.columns)}")
    print()
    print("Required columns:")
    for col in REQUIRED_COLUMNS:
        status = "OK" if col in df.columns else "MISSING"
        print(f"  {col}: {status}")
    print()
    print("Null counts (required):")
    for col in present_required:
        print(f"  {col}: {null_counts[col]}")
    print()
    print("Invalid value counts:")
    for k, v in invalid.items():
        print(f"  {k}: {v}")
    print()
    print(f"r scale: {r_scale}")
    print(f"sigma scale: {sigma_scale}")
    print(f"Duplicate rows: {duplicate_rows}")
    print()
    print("Moneyness (all / clean):")
    print(f"  ITM: {moneyness_counts.get('ITM', 0)} / {clean_moneyness.get('ITM', 0)}")
    print(f"  ATM: {moneyness_counts.get('ATM', 0)} / {clean_moneyness.get('ATM', 0)}")
    print(f"  OTM: {moneyness_counts.get('OTM', 0)} / {clean_moneyness.get('OTM', 0)}")
    print()
    print(f"Clean rows: {clean_count:,} ({clean_count / total_rows * 100:.2f}%)")
    print(f"Benchmark-ready (count + moneyness): {'yes' if benchmark_ok else 'no'}")
    print()
    print(f"VERDICT: {verdict}")
    print(explanation)
    print()
    print(f"Report written to: {OUTPUT_MD.resolve()}")

    return 0 if verdict == "READY" else (0 if verdict == "READY WITH MINOR WARNINGS" else 1)


if __name__ == "__main__":
    raise SystemExit(main())
