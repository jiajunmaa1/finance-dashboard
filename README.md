# Macro Monitor: US & Australia

A free, self-refreshing macroeconomic dashboard. It pulls key indicators from official public APIs, stores them as local JSON files, and serves them as a static website with interactive charts. Hosting is free on GitHub Pages; it can also run entirely on your machine.

## Pages

| Page | What's on it |
|---|---|
| **United States** (`index.html`) | **Liquidity regime quadrant** (Fed balance sheet growth vs real policy rate), Fed balance sheet, Fed funds rate and target range vs **FOMC median projections**, CPI / core CPI / core PCE (with FOMC projections), unemployment (with FOMC projection), Treasury yields (3M–30Y), yield-curve slope (10Y−2Y, 10Y−3M), **VIX**, **high-yield (junk) and investment-grade spreads**, with NBER recession shading |
| **Australia** (`australia.html`) | RBA balance sheet, **RBA cash rate** vs market-implied path (1/3/6-month bank bills), CPI and trimmed mean (2–3% target band), unemployment (SA and trend), AGS yields (2Y–10Y), 10Y−2Y slope, **A-VIX** (with US VIX for reference), BBB and A corporate spreads to AGS |
| **Global** (`global.html`) | Brent and WTI crude (plus the Brent − WTI spread), oil volatility (OVX), Henry Hub gas, copper, the RBA commodity price index in US$ (all items, bulk, base metals, rural), the broad US dollar index, global economic policy uncertainty |
| **Definitions** (`definitions.html`) | How to interpret every indicator: rules of thumb, thresholds, a US ↔ AU equivalents table, and how the liquidity regimes are defined |

Every dashboard page has KPI tiles (latest value, change, as-of date), hover tooltips on every chart, a date-range slicer (1Y / 2Y / 5Y / 10Y / Max or custom dates), theme filters (policy, inflation & jobs, bonds, risk & credit), a recession-shading toggle (US), per-chart table view and CSV download, light/dark themes, and badges for stale or lagging data.

## Quick start (local)

Requires Python 3.10+. No third-party packages are needed.

```bash
cp .env.example .env          # add your free FRED API key (needed for US data)
make refresh                  # or: python3 -m pipeline
make serve                    # or: python3 -m http.server -d site 8000
# open http://localhost:8000
```

Get a FRED key (free, instant) at <https://fred.stlouisfed.org/docs/api/api_key.html>. Without it the Australian page still works; US charts show a "needs API key" notice.

> Open the site through the local server. Opening the HTML files directly (`file://`) blocks the data fetch.

## Free hosting on GitHub Pages

1. Push this repo to GitHub.
2. **Settings → Pages → Source: GitHub Actions.**
3. **Settings → Secrets and variables → Actions → New repository secret:** `FRED_API_KEY`.
4. **Actions → "Refresh data and deploy" → Run workflow.**

The workflow then refreshes and redeploys twice a day. Click **Run workflow** any time for a manual refresh.

## Data sources

| Source | Used for | Key needed |
|---|---|---|
| [FRED API](https://fred.stlouisfed.org/docs/api/fred/) (St. Louis Fed) | All US series, FOMC projections, ICE BofA spreads, VIX, NBER recessions, Fed balance sheet | Free key |
| [RBA statistical tables](https://www.rba.gov.au/statistics/tables/) | Cash rate, bank bills, AGS yields, corporate yields, labour force, quarterly CPI, RBA balance sheet (A1) | No |
| [ABS Data API](https://www.abs.gov.au/about/data-services/application-programming-interfaces-apis/data-api-user-guide) | Monthly CPI and trimmed mean (from Apr 2025) | No |
| Yahoo Finance / FT Markets | S&P/ASX 200 VIX only | No (best effort) |

## Known limitations

- **A-VIX** has no official free API. When Yahoo is rate-limited, FT Markets supplies daily closes for up to six calendar years. The US VIX is plotted alongside as a fallback reference.
- **RBA rate projections don't exist** (the RBA publishes no dot plot). The Australian page shows the market-implied path from bank bill rates instead. The RBA's OIS series, a cleaner measure, were discontinued in Dec 2022.
- **Australia has no liquid junk-bond market.** BBB non-financial corporate spreads (computed from RBA F3 − F2.1) are the closest regional equivalent.

## Repository layout

```
pipeline/            Python data pipeline (stdlib only)
  catalog.py         ← every series, chart and tile is defined here
  build.py           fetch → validate → fallback → write JSON bundles
  sources/           adapters: fred.py, rba.py, abs.py, yahoo.py, ft.py
  transforms.py      stitch / spread / year-end / recession ranges
site/                static website (deployed as-is)
  index.html, australia.html, global.html, definitions.html
  assets/            dashboard.js, styles.css, theme.js
  data/              generated JSON (git-ignored)
tests/               offline unit tests
.github/workflows/   scheduled refresh + Pages deploy
```

See [INFRASTRUCTURE.md](INFRASTRUCTURE.md) for the architecture, [DOCUMENTATION.md](DOCUMENTATION.md) for how each process works and how to extend it, and [TODO.md](TODO.md) for the setup steps and decisions that need you.
