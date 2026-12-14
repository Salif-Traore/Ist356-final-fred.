"""
analysis.py -- stage 1: acquire the three FRED series over HTTP.

Did the Fed's 2022-2023 rate hikes cool inflation without breaking the
labor market? This script pulls CPIAUCSL (CPI), FEDFUNDS (fed funds
rate), and UNRATE (unemployment rate) directly from FRED's public CSV
endpoint, with a local-cache fallback if the request fails.
"""

import io
import os
import requests
import pandas as pd

DATA_DIR = "data"
FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
SERIES_IDS = ["CPIAUCSL", "FEDFUNDS", "UNRATE"]


def fetch_series(series_id: str) -> pd.DataFrame:
    """Fetch one FRED series as a DataFrame, caching it locally.

    Tries a live HTTP GET against FRED's public CSV endpoint first. If
    that fails (network error, bad status code, bad CSV), falls back to
    a cached copy in data/, if one exists from a previous successful run.
    """
    os.makedirs(DATA_DIR, exist_ok=True)
    cache_path = f"{DATA_DIR}/{series_id}.csv"
    url = FRED_CSV_URL.format(series_id=series_id)

    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        df = pd.read_csv(io.StringIO(response.text))
        df.to_csv(cache_path, index=False)
        print(f"{series_id}: fetched {len(df)} rows from FRED, cached to {cache_path}")
    except (requests.RequestException, pd.errors.ParserError) as exc:
        if os.path.exists(cache_path):
            print(f"{series_id}: live fetch failed ({exc}); using cached copy")
            df = pd.read_csv(cache_path)
        else:
            raise RuntimeError(
                f"{series_id}: fetch failed and no cached copy at {cache_path}"
            ) from exc

    return df


if __name__ == "__main__":
    for sid in SERIES_IDS:
        data = fetch_series(sid)
        print(data.tail(3))
        print()
