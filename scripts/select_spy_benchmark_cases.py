"""
Select official SPY benchmark/demo cases from the audited project dataset.

Reads:  data/processed/spy_options_project_dataset.csv
Writes: data/processed/spy_selected_benchmark_cases.csv
        docs/data/spy_selected_benchmark_cases.md

Does not run pricers or modify backend algorithm files.
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    import numpy as np
    import pandas as pd
except ImportError as exc:  # pragma: no cover
    print(
        "This script requires pandas and numpy. Install with: pip install pandas numpy",
        file=sys.stderr,
    )
    raise SystemExit(1) from exc


ROOT = Path(__file__).resolve().parent.parent
SOURCE_PATH = ROOT / "data" / "processed" / "spy_options_project_dataset.csv"
OUTPUT_CSV = ROOT / "data" / "processed" / "spy_selected_benchmark_cases.csv"
OUTPUT_MD = ROOT / "docs" / "data" / "spy_selected_benchmark_cases.md"

REQUIRED_COLUMNS = ["S", "K", "T", "r", "sigma", "market_option_price"]
OUTPUT_DATA_COLUMNS = [
    "quote_date",
    "expiry_date",
    "option_type",
    "S",
    "K",
    "T",
    "r",
    "sigma",
    "market_option_price",
    "bid",
    "ask",
    "open_interest",
]
CALCULATED_COLUMNS = ["moneyness", "distance_to_money", "case_type"]
CASES_PER_BUCKET = 3
BUCKETS = ("ITM", "ATM", "OTM")
ATM_DISTANCE_THRESHOLD = 0.02
T_MIN_PREFERRED = 0.03
T_MAX_PREFERRED = 1.5
T_HARD_MIN = 0.01


def assign_case_type(s: float, k: float) -> str:
    distance = abs(s - k) / k if k > 0 else float("nan")
    if distance <= ATM_DISTANCE_THRESHOLD:
        return "ATM"
    if s > k:
        return "ITM"
    if s < k:
        return "OTM"
    return "ATM"


def filter_clean_rows(df: pd.DataFrame) -> pd.DataFrame:
    work = df.copy()
    for col in REQUIRED_COLUMNS:
        work[col] = pd.to_numeric(work[col], errors="coerce")

    mask = work[REQUIRED_COLUMNS].notna().all(axis=1)
    mask &= work["S"] > 0
    mask &= work["K"] > 0
    mask &= work["T"] > 0
    mask &= work["sigma"] > 0
    mask &= work["market_option_price"] >= 0
    mask &= work["r"].notna()

    if "option_type" in work.columns:
        mask &= work["option_type"].astype(str).str.lower() == "call"

    return work.loc[mask].copy()


def enrich_rows(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["moneyness"] = out["S"] / out["K"]
    out["distance_to_money"] = (out["S"] - out["K"]).abs() / out["K"]
    out["case_type"] = [
        assign_case_type(float(s), float(k)) for s, k in zip(out["S"], out["K"], strict=True)
    ]
    return out


def row_score(
    row: pd.Series,
    bucket_median_price: float,
    global_median_sigma: float,
    global_median_t: float,
) -> float:
    price = float(row["market_option_price"])
    sigma = float(row["sigma"])
    t_val = float(row["T"])

    price_penalty = abs(np.log1p(price) - np.log1p(bucket_median_price))
    sigma_penalty = abs(sigma - global_median_sigma)
    t_center_penalty = abs(t_val - global_median_t)

    t_range_penalty = 0.0
    if t_val < T_HARD_MIN:
        t_range_penalty += 50.0 + (T_HARD_MIN - t_val) * 200.0
    elif t_val < T_MIN_PREFERRED:
        t_range_penalty += (T_MIN_PREFERRED - t_val) * 20.0
    if t_val > T_MAX_PREFERRED:
        t_range_penalty += (t_val - T_MAX_PREFERRED) * 5.0

    return price_penalty + sigma_penalty + t_center_penalty + t_range_penalty


def rows_are_nearly_identical(a: pd.Series, b: pd.Series) -> bool:
    if abs(float(a["S"]) - float(b["S"])) / float(a["S"]) > 0.002:
        return False
    if abs(float(a["K"]) - float(b["K"])) / float(a["K"]) > 0.002:
        return False
    if abs(float(a["T"]) - float(b["T"])) > 0.02:
        return False
    if abs(float(a["sigma"]) - float(b["sigma"])) > 0.02:
        return False
    if abs(float(a["market_option_price"]) - float(b["market_option_price"])) < 0.05:
        return True
    return (
        str(a.get("quote_date", "")) == str(b.get("quote_date", ""))
        and float(a["K"]) == float(b["K"])
        and float(a["T"]) == float(b["T"])
    )


def select_bucket_rows(
    bucket_df: pd.DataFrame,
    global_median_sigma: float,
    global_median_t: float,
    count: int,
) -> list[pd.Series]:
    if bucket_df.empty:
        return []

    median_price = float(bucket_df["market_option_price"].median())
    scored = bucket_df.copy()
    scored["_score"] = scored.apply(
        lambda row: row_score(row, median_price, global_median_sigma, global_median_t),
        axis=1,
    )
    scored = scored.sort_values("_score", kind="mergesort")

    selected: list[pd.Series] = []
    for _, row in scored.iterrows():
        if any(rows_are_nearly_identical(row, prev) for prev in selected):
            continue
        selected.append(row)
        if len(selected) >= count:
            break
    return selected


def build_labels(selected_by_bucket: dict[str, list[pd.Series]]) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for bucket in BUCKETS:
        prefix = f"SPY_{bucket}"
        for index, row in enumerate(selected_by_bucket.get(bucket, []), start=1):
            record = {col: row.get(col, pd.NA) for col in OUTPUT_DATA_COLUMNS if col in row.index}
            for col in CALCULATED_COLUMNS:
                record[col] = row[col]
            record["label"] = f"{prefix}_{index}"
            record["is_primary_demo"] = index == 1
            rows.append(record)

    columns = ["label", "is_primary_demo", *CALCULATED_COLUMNS, *OUTPUT_DATA_COLUMNS]
    return pd.DataFrame(rows, columns=columns)


def format_markdown_table(df: pd.DataFrame) -> str:
    display_cols = [
        "label",
        "case_type",
        "quote_date",
        "expiry_date",
        "S",
        "K",
        "T",
        "r",
        "sigma",
        "market_option_price",
        "moneyness",
        "distance_to_money",
    ]
    present = [c for c in display_cols if c in df.columns]
    view = df[present].copy()
    for col in ("S", "K", "T", "r", "sigma", "market_option_price", "moneyness", "distance_to_money"):
        if col in view.columns:
            view[col] = view[col].map(lambda x: f"{float(x):.6g}" if pd.notna(x) else "")
    headers = list(view.columns)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in view.iterrows():
        lines.append("| " + " | ".join(str(row[c]) for c in headers) + " |")
    return "\n".join(lines)


def write_markdown(
    selection_time: str,
    clean_count: int,
    selected: pd.DataFrame,
    selection_notes: dict[str, str],
) -> None:
    counts = selected["case_type"].value_counts().to_dict()
    body = f"""# SPY Selected Benchmark Cases

## Dataset source

`data/processed/spy_options_project_dataset.csv`

The dataset is not included in the repository. See [the dataset notes](spy_project_dataset.md) for the columns it needs.

## Selection date/time

{selection_time}

## Clean-row filter

Rows were kept only when:

- `option_type == "call"` (when the column exists)
- `S > 0`, `K > 0`, `T > 0`, `sigma > 0`
- `market_option_price >= 0`
- `r` is numeric and not null
- no nulls in required columns: {", ".join(f"`{c}`" for c in REQUIRED_COLUMNS)}

**Clean rows available:** {clean_count:,}

## ITM / ATM / OTM definitions

Calculated per row (ATM checked first):

- `distance_to_money = |S - K| / K`
- `moneyness = S / K`
- **ATM** if `distance_to_money <= 0.02`
- **ITM** if `S > K` and `distance_to_money > 0.02`
- **OTM** if `S < K` and `distance_to_money > 0.02`

## Selected cases ({len(selected)} total)

Primary demo cases are `SPY_ITM_1`, `SPY_ATM_1`, and `SPY_OTM_1` (`is_primary_demo == True`).

{format_markdown_table(selected)}

## Why these rows were selected

Selection scores each clean candidate within its bucket and prefers:

- market prices near the bucket median (avoids extreme outliers)
- `sigma` near the dataset median
- moderate time to expiry (`T` between about {T_MIN_PREFERRED} and {T_MAX_PREFERRED} years when possible)
- diverse rows (skips near-duplicates on spot, strike, expiry, and price)

Per-bucket notes:

- **ITM:** {selection_notes.get("ITM", "n/a")}
- **ATM:** {selection_notes.get("ATM", "n/a")}
- **OTM:** {selection_notes.get("OTM", "n/a")}

## How this file is used

- **Repeated benchmark runs:** fixed CSV rows so Black-Scholes and Monte Carlo timings stay comparable across runs
- **Result tables:** readable labels (`SPY_ITM_1`, etc.) tied to real market quotes

## Monte Carlo note

`N` is **not** stored in this CSV. Monte Carlo path count remains an experiment parameter chosen at run time (API request or benchmark driver), not part of the official market dataset.

## Output artifact

`data/processed/spy_selected_benchmark_cases.csv`

Selected counts in this run: ITM={counts.get("ITM", 0)}, ATM={counts.get("ATM", 0)}, OTM={counts.get("OTM", 0)}.
"""
    OUTPUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_MD.write_text(body, encoding="utf-8")


def main() -> int:
    if not SOURCE_PATH.is_file():
        print(
            f"Dataset not found: {SOURCE_PATH}\n"
            "It is not included in this repository. Add the options file and run "
            "scripts/prepare_spy_project_dataset.py first.\n"
            f"Columns needed: {', '.join(REQUIRED_COLUMNS)}",
            file=sys.stderr,
        )
        return 1

    selection_time = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    raw = pd.read_csv(SOURCE_PATH)
    clean = filter_clean_rows(raw)
    enriched = enrich_rows(clean)

    global_median_sigma = float(enriched["sigma"].median())
    global_median_t = float(enriched["T"].median())

    selected_by_bucket: dict[str, list[pd.Series]] = {}
    selection_notes: dict[str, str] = {}

    for bucket in BUCKETS:
        bucket_df = enriched.loc[enriched["case_type"] == bucket]
        picked = select_bucket_rows(
            bucket_df, global_median_sigma, global_median_t, CASES_PER_BUCKET
        )
        selected_by_bucket[bucket] = picked
        if len(picked) < CASES_PER_BUCKET:
            selection_notes[bucket] = (
                f"only {len(picked)} row(s) selected (insufficient diverse candidates)"
            )
        else:
            selection_notes[bucket] = (
                f"picked {CASES_PER_BUCKET} diverse rows with moderate T and "
                f"market prices near bucket median "
                f"({float(bucket_df['market_option_price'].median()):.4g} median)"
            )

    selected_df = build_labels(selected_by_bucket)
    if len(selected_df) != 9:
        print(
            f"WARNING: expected 9 selected rows, got {len(selected_df)}",
            file=sys.stderr,
        )

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    selected_df.to_csv(OUTPUT_CSV, index=False)
    write_markdown(selection_time, len(clean), selected_df, selection_notes)

    itm_n = int((selected_df["case_type"] == "ITM").sum())
    atm_n = int((selected_df["case_type"] == "ATM").sum())
    otm_n = int((selected_df["case_type"] == "OTM").sum())

    print("SPY BENCHMARK CASE SELECTION")
    print("=" * 60)
    print(f"Source: {SOURCE_PATH}")
    print(f"Total clean rows: {len(clean):,}")
    print(f"Selected ITM: {itm_n}")
    print(f"Selected ATM: {atm_n}")
    print(f"Selected OTM: {otm_n}")
    print(f"Output CSV: {OUTPUT_CSV.resolve()}")
    print(f"Output markdown: {OUTPUT_MD.resolve()}")
    print("=" * 60)

    return 0 if len(selected_df) == 9 else 1


if __name__ == "__main__":
    raise SystemExit(main())
