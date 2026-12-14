# Did the Fed's 2022-2023 rate hikes cool inflation without breaking the labor market?

This project builds a small data pipeline that pulls three Federal
Reserve Economic Data (FRED) series — CPI (CPIAUCSL), the federal funds
rate (FEDFUNDS), and the unemployment rate (UNRATE) — cleans and merges
them, computes year-over-year CPI inflation, and produces a two-panel
chart comparing inflation and rate hikes against unemployment from
January 2019 through the most recent available month. The goal is to
see, from the data itself, whether the Fed's 2022-2023 tightening cycle
brought inflation down without pushing unemployment up.

## How to run it

1. Clone this repo (or open it in a GitHub Codespace).
2. Install dependencies: `pip install -r requirements.txt`
3. Run the pipeline: `python analysis.py`

This prints missing-value counts for each series, the merged row count
and date range, a summary table (min/max/mean/date-of-max for
inflation, the fed funds rate, and unemployment), and saves:
- `output/merged_data.csv` — the cleaned, merged monthly dataset
- `output/summary.csv` — the summary table
- `output/chart.png` — the two-panel chart

No API key is required. The script fetches each series live from
FRED's public CSV endpoint (`https://fred.stlouisfed.org/graph/fredgraph.csv`),
retrying a few times with a longer timeout before falling back to a
cached copy in `data/` from a previous successful run (included in this
repo so the pipeline still runs even if FRED is unreachable).

## Data sources

- CPIAUCSL (Consumer Price Index for All Urban Consumers), FRED,
  https://fred.stlouisfed.org/series/CPIAUCSL
- FEDFUNDS (Federal Funds Effective Rate), FRED,
  https://fred.stlouisfed.org/series/FEDFUNDS
- UNRATE (Unemployment Rate), FRED,
  https://fred.stlouisfed.org/series/UNRATE

All three accessed December 2026.

## AI use statement

I used Claude (Anthropic) throughout this project: to help design the
data-acquisition approach (fetching live over HTTP with retries and a
local-cache fallback, rather than relying on manually downloaded
files), and to help write the pandas cleaning/merge/date-handling code
and the matplotlib chart code. One specific example of AI output being
wrong and needing a fix: the first version of the fetch function used
a 10-second request timeout with no retry. When I ran it, FRED's
endpoint was slow enough that it crashed partway through (it fetched
CPIAUCSL but then threw an unhandled error on FEDFUNDS). I pasted the
traceback back to Claude, which identified the timeout as the cause
and rewrote the function with a longer timeout and a retry loop; I
re-ran it and confirmed all three series fetched successfully. That
fix is visible as its own commit in the history. I ran and reviewed
every piece of this code myself in a GitHub Codespace and checked the
output numbers against FRED's own published values before relying on
them.
