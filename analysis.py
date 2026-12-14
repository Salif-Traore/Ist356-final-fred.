"""
analysis.py -- Did the Fed's 2022-2023 rate hikes cool inflation without
breaking the labor market?

Pulls CPIAUCSL (CPI), FEDFUNDS (fed funds rate), and UNRATE (unemployment
rate) directly from FRED's public CSV endpoint (with a local-cache
fallback if the request fails), cleans and merges them, computes
year-over-year CPI inflation, saves the merged dataset, prints a
summary table, and saves a two-panel chart.
"""

import io
import os
import time
import requests
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

DATA_DIR = "data"
OUTPUT_DIR = "output"
FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
SERIES_IDS = ["CPIAUCSL", "FEDFUNDS", "UNRATE"]
MAX_ATTEMPTS = 3
TIMEOUT_SECONDS = 30
WINDOW_START = "2019-01-01"


def fetch_series(series_id: str) -> pd.DataFrame:
    """Fetch one FRED series as a DataFrame, retrying before falling back.

    Tries a live HTTP GET against FRED's public CSV endpoint up to
    MAX_ATTEMPTS times. If every attempt fails (network error, bad
    status code, bad CSV), falls back to a cached copy in data/, if one
    exists from a previous successful run.
    """
    os.makedirs(DATA_DIR, exist_ok=True)
    cache_path = f"{DATA_DIR}/{series_id}.csv"
    url = FRED_CSV_URL.format(series_id=series_id)

    last_exc = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = requests.get(url, timeout=TIMEOUT_SECONDS)
            response.raise_for_status()
            df = pd.read_csv(io.StringIO(response.text))
            df.to_csv(cache_path, index=False)
            print(f"{series_id}: fetched {len(df)} rows from FRED (attempt {attempt})")
            return df
        except (requests.RequestException, pd.errors.ParserError) as exc:
            last_exc = exc
            print(f"{series_id}: attempt {attempt}/{MAX_ATTEMPTS} failed ({exc})")
            time.sleep(1)

    if os.path.exists(cache_path):
        print(f"{series_id}: all live attempts failed; using cached copy")
        return pd.read_csv(cache_path)

    raise RuntimeError(
        f"{series_id}: fetch failed after {MAX_ATTEMPTS} attempts and no cached copy"
    ) from last_exc


def clean_series(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Parse the date column, coerce values to numeric, index by date.

    FRED CSVs use 'observation_date' (newer exports) or 'DATE' (older)
    for the date column, and name the value column after the series ID.
    """
    df = df.copy()
    df.columns = [c.strip() for c in df.columns]
    date_col = "observation_date" if "observation_date" in df.columns else "DATE"
    value_col = [c for c in df.columns if c != date_col][0]

    df[date_col] = pd.to_datetime(df[date_col])
    df = df.sort_values(date_col).set_index(date_col)
    df[column] = pd.to_numeric(df[value_col], errors="coerce")

    missing = df[column].isna().sum()
    print(f"{column}: {missing} missing value(s) out of {len(df)} rows")

    return df[[column]]


def build_dataset() -> pd.DataFrame:
    """Fetch, clean, and merge all three series into one monthly frame."""
    cpi = clean_series(fetch_series("CPIAUCSL"), "CPIAUCSL")
    fedfunds = clean_series(fetch_series("FEDFUNDS"), "FEDFUNDS")
    unrate = clean_series(fetch_series("UNRATE"), "UNRATE")

    cpi["inflation_yoy"] = cpi["CPIAUCSL"].pct_change(periods=12) * 100

    merged = cpi.join(fedfunds, how="inner").join(unrate, how="inner")
    merged = merged.loc[merged.index >= WINDOW_START]

    print(f"\nMerged rows: {len(merged)}")
    print(f"Date range: {merged.index.min().strftime('%Y-%m')} to "
          f"{merged.index.max().strftime('%Y-%m')}")

    return merged


def save_dataset(data: pd.DataFrame) -> str:
    """Save the merged dataset to output/ for downstream use."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_path = f"{OUTPUT_DIR}/merged_data.csv"
    data.to_csv(out_path)
    print(f"Saved merged dataset to {out_path}")
    return out_path


def summary_table(data: pd.DataFrame) -> pd.DataFrame:
    """Min, max, mean, and the date of the max, for each series."""
    rows = {}
    for col in ["inflation_yoy", "FEDFUNDS", "UNRATE"]:
        series = data[col].dropna()
        rows[col] = {
            "min": round(series.min(), 2),
            "max": round(series.max(), 2),
            "mean": round(series.mean(), 2),
            "date_of_max": series.idxmax().strftime("%Y-%m"),
        }
    table = pd.DataFrame(rows).T
    print("\nSummary table:")
    print(table)
    table.to_csv(f"{OUTPUT_DIR}/summary.csv")
    return table


def make_chart(data: pd.DataFrame, summary: pd.DataFrame, out_path: str) -> None:
    """Two stacked panels sharing one x-axis: inflation + fed funds on top,
    unemployment on the bottom."""
    fig, (ax_top, ax_bottom) = plt.subplots(
        2, 1, figsize=(10, 7), sharex=True,
        gridspec_kw={"height_ratios": [2, 1]},
    )

    ax_top.plot(data.index, data["inflation_yoy"], label="CPI inflation (YoY, %)",
                color="#c0392b", linewidth=1.8)
    ax_top.plot(data.index, data["FEDFUNDS"], label="Federal funds rate (%)",
                color="#2980b9", linewidth=1.8)
    ax_top.set_ylabel("Percent")
    ax_top.legend(loc="upper left")
    ax_top.set_title(
        "Inflation peaked before the Fed finished hiking, and unemployment "
        "never broke"
    )

    peak_date = summary.loc["inflation_yoy", "date_of_max"]
    peak_val = summary.loc["inflation_yoy", "max"]
    ax_top.annotate(
        f"Inflation peak\n{peak_date} ({peak_val}%)",
        xy=(pd.Timestamp(peak_date), peak_val),
        xytext=(20, 20), textcoords="offset points",
        arrowprops={"arrowstyle": "->"},
    )

    first_hike = data.loc[data["FEDFUNDS"] > data["FEDFUNDS"].shift(1) + 0.2].index
    first_hike = first_hike[first_hike >= "2022-01-01"]
    if len(first_hike):
        hike_date = first_hike[0]
        hike_val = data.loc[hike_date, "FEDFUNDS"]
        ax_top.annotate(
            f"First major hike\n{hike_date.strftime('%Y-%m')}",
            xy=(hike_date, hike_val),
            xytext=(20, -40), textcoords="offset points",
            arrowprops={"arrowstyle": "->"},
        )

    ax_bottom.plot(data.index, data["UNRATE"], color="#27ae60", linewidth=1.8)
    ax_bottom.set_ylabel("Percent")
    ax_bottom.set_xlabel("Date")
    ax_bottom.set_title("Unemployment rate")

    ax_bottom.xaxis.set_major_locator(mdates.YearLocator())
    ax_bottom.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    fig.text(
        0.01, 0.01,
        "Source: FRED series CPIAUCSL, FEDFUNDS, UNRATE, accessed Dec 2026.",
        fontsize=8, color="gray",
    )

    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out_path, dpi=200)
    print(f"\nChart saved to {out_path}")


if __name__ == "__main__":
    dataset = build_dataset()
    save_dataset(dataset)
    stats = summary_table(dataset)
    make_chart(dataset, stats, f"{OUTPUT_DIR}/chart.png")
