"""
analysis.py -- stage 1: acquire the three FRED series over HTTP.

Did the Fed's 2022-2023 rate hikes cool inflation without breaking the
labor market? This script pulls CPIAUCSL (CPI), FEDFUNDS (fed funds
rate), and UNRATE (unemployment rate) directly from FRED's public CSV
endpoint, with a local-cache fallback if the request fails.

v2: the first version used a 10s timeout with no retry. In practice
FRED's CSV endpoint is sometimes slow enough to exceed that, so this
version retries a few times with a longer timeout before falling back
to the cache.
"""

import io
import os
import time
import requests
import pandas as pd

DATA_DIR = "data"
FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
SERIES_IDS = ["CPIAUCSL", "FEDFUNDS", "UNRATE"]
MAX_ATTEMPTS = 3
TIMEOUT_SECONDS = 30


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


if __name__ == "__main__":
    for sid in SERIES_IDS:
        data = fetch_series(sid)
        print(data.tail(3))
        print()
