# Documentation

How the processes work, how to operate them, and how to extend the dashboard.

## 1. Refreshing data

| How | Command / action |
|---|---|
| Locally | `make refresh` (= `python3 -m pipeline`) |
| Hosted, on schedule | Automatic at 21:17 and 08:17 UTC |
| Hosted, on demand | GitHub → Actions → *Refresh data and deploy* → **Run workflow** |

CLI options:

```
python -m pipeline [--out DIR] [--strict] [--seed-url URL]
  --out       output directory (default site/data)
  --strict    exit 1 if any series is stale or failed (useful for alerting)
  --seed-url  deployed site to copy previous bundles from when none exist locally
```

`FRED_API_KEY` is read from the environment, or from `.env` in the repo root.

The run prints one line per series:

```
[ok   ] au_cash_daily        4042 pts  last=2026-12-18
[STALE] au_avix               3800 pts  last=2026-12-17  FetchError: Yahoo Finance unavailable …
[ERROR] us_vix                   0 pts  last=-  MissingKeyError: FRED_API_KEY is not set
```

Exit codes: `0` success (including partial failures, unless `--strict`), `1` strict mode with failures, `2` every series failed.

## 2. Pipeline steps (`pipeline/build.py`)

1. **Work out what to fetch.** `needed_keys()` collects every series referenced by a chart, tile, band, reference line or recession setting, plus the inputs of derived series. Raw series run first, then derived ones.
2. **Load previous bundles.** These come from `site/data/<page>.json`, or from `--seed-url` if missing. They are the fallback.
3. **Fetch each raw series** through its source adapter:
   - `fred.fetch(id, units=…)` calls the FRED `series/observations` endpoint. `units="pc1"` asks FRED to compute year-on-year % change (used for CPI and PCE).
   - `rba.fetch(table, series_id)` downloads `rba.gov.au/statistics/tables/csv/<table>-data.csv` once per table. It locates the `Series ID` header row and parses dates in any of the RBA's formats (`04-Jan-2011`, `31/01/2011`, `28-Feb-11`).
   - `abs_src.fetch(flow, key)` calls the SDMX REST endpoint with `Accept: text/csv`. Periods are mapped to period-end dates to match the RBA convention.
   - `yahoo.fetch(symbol)` tries the chart endpoint on two hosts, then a cookie+crumb handshake.
4. **Post-process.** FRED annual projections (dated `YYYY-01-01`) move to `YYYY-12-31`. History is trimmed to `START_DATE` (2000-01-01) and values are rounded to 4 decimals.
5. **Validate:** non-empty, within `bounds`, and no >50% shrink vs the previous run.
6. **Fallback on any exception.** The previous data is kept with `status: "stale"` and `error`; with no previous data the status is `"error"`.
7. **Derive** (`transforms.py`):
   - `stitch(history, recent)`: use recent data where it exists and prepend older history. Used for RBA quarterly CPI → ABS monthly CPI, and the monthly cash rate (pre-2011) → daily.
   - `spread(a, b, align)`: a − b joined on date or calendar month. Used for curve slope, bank bill − cash, and corporate spreads (F3 − F2.1).
   - `asof_spread(a, b)`: a minus the latest b observation on or before each a date. Used for real policy rates (monthly rate − latest core inflation print, which may be quarterly).
   - `yoy(series, smooth=4)`: % change vs about one year earlier, computed on a 4-observation moving average. Used for balance sheet growth.
   - `to_ranges(USREC)`: turns the 0/1 recession indicator into shaded date ranges.
8. **Flag overdue series.** A series is overdue if its last observation is older than 10 / 80 / 200 days (daily / monthly / quarterly).
9. **Write** `us.json`, `au.json` and `status.json`.

### Bundle format (`site/data/<page>.json`)

```jsonc
{
  "page": "au", "title": "Australia", "generated_at": "2026-12-21T04:51:00+00:00",
  "groups": [{"id": "policy", "label": "Policy rates"}, …],
  "tiles":  [{"key": "au_cash", "label": "RBA cash rate target", "compare": "1m", "def": "policy-rate"}, …],
  "charts": [{"id": "au-policy", "group": "policy", "title": "…", "unit": "%", "series": [{"key": "au_cash", "slot": 1, "style": "step"}, …], …}],
  "recessions": [["2020-03-01", "2020-04-01"]] | null,
  "series": {
    "au_cash": {"label": "Cash rate target", "unit": "%", "frequency": "Daily",
                "source": {"name": "RBA table F1.1 + RBA table F1 (computed)", "url": "…"},
                "status": "ok" | "stale" | "error", "error": null, "last_success": "…",
                "overdue": false, "last_date": "2026-12-18",
                "data": [["2000-01-31", 5.5], …]}
  }
}
```

## 3. Front end (`site/assets/dashboard.js`)

- The page declares `<body data-page="us">`. The script fetches `data/us.json` and renders the header, filters, tiles and charts from it. Region-specific logic lives only in `catalog.py`.
- **Tiles:** latest value, plus the change vs the previous release (`compare: "prev"`, used for monthly data) or vs about 30 days earlier (`"1m"`, used for daily market data). Changes in % series are shown in percentage points.
- **Charts** use ECharts with a time axis:
  - Style `step` is used for policy rates. `projection` draws dashed lines with dots, in the same colour as the series it projects.
  - `bands` draws a shaded range from two series (the Fed target range).
  - `refLines` and `refSeries` draw dashed thresholds (2% target, VIX 20/30, longer-run neutral rate). `refAreas` shades bands (RBA 2–3%).
  - The y-axis always stretches to include thresholds.
- **Tooltips:** a crosshair follows the pointer. The tooltip looks up each visible series' nearest observation itself, because ECharts' default drops series whose dates differ slightly. It hides points too far from the hovered date (e.g. a 2028 projection when hovering 2015), and shows an observation's own date when it differs from the hovered date.
- **Slicers:** range presets or custom dates (applied to every chart); group chips (show or hide chart cards); the recession toggle; and legend clicks, which hide series and persist across range changes.
- **Accessibility:** every chart has a *Table* view (latest 36 rows) and a *CSV* download (full history). Identity never relies on colour alone (legend plus line style). Light and dark palettes are validated for colour-vision deficiency.
- **Preferences:** theme and filter state are stored in `localStorage` (per browser, optional).

### Liquidity regime quadrant

A chart with `"type": "quadrant"` takes an `x` series (real policy rate) and a `y` series (balance sheet YoY %), each with a `threshold`.

- **Points.** The front end joins the two series on calendar month (last reading in each month) and classifies each month as `expanding|contracting` × `high|low`.
- **Display.** It draws the scatter path (older months fade), a regime timeline, and the playbook table: allocation, favoured profile, and the share of months spent in each regime over the selected range. The current regime is highlighted.
- **Threshold selector.** It overrides the `x` threshold per viewer (stored in the browser) using the choices in `PLAYBOOK["thresholds"]`.
- **Editing the playbook.** Regime names, allocations, favoured profiles and colours all live in `PLAYBOOK` in `pipeline/catalog.py`. Edit them there and re-run the pipeline.

## 4. Adding or changing an indicator

All changes go in `pipeline/catalog.py`.

1. Add a series to `SERIES`:
   ```python
   "us_breakeven_10y": fred("T10YIE", "10Y breakeven inflation", "Daily", INFL),
   # RBA:   rba("f2", "FCMYGBAGID", "Indexed bond yield", "Daily", RATE)
   # ABS:   abs_("CPI,2.0.0", "3.999903.20.50.M", "Weighted median, YoY", "Monthly", INFL)
   # Derived: derived("spread", ["us_10y", "us_breakeven_10y"], "10Y real yield", "Daily", RATE)
   ```
   Find IDs on the FRED series page, in the "Series ID" row of an RBA CSV, or from ABS codelists (`https://data.api.abs.gov.au/rest/dataflow/ABS/CPI/2.0.0?references=all`).
2. Reference it from a chart's `series` list (choose `slot` 1–4 for its colour) or add a new chart or tile to `PAGES[...]`. Use `def` to link to a definitions anchor.
3. Run `python -m pipeline` and reload the page. No front-end changes are needed.
4. If it's a new concept, add a `<section class="def-card" id="…">` to `site/definitions.html`.

Keep charts to four or fewer series. The four colour slots are a colour-blind-safe set; a fifth hue would break that.

## 5. Troubleshooting

| Symptom | Fix |
|---|---|
| Page says "Couldn't load data/…json" | Run `python -m pipeline`, and serve via `python3 -m http.server -d site 8000` rather than opening the file directly |
| US page: "needs a FRED API key" | Add `FRED_API_KEY` to `.env` (local) or repository secrets (hosted) |
| A-VIX "Unavailable"/"Stale" | Yahoo rate-limiting. It recovers on a later run; nothing to do |
| "⏱ Source lagging" | Check the source's release calendar. If the series was discontinued, swap the ID in `catalog.py` (this happened with RBA OIS in 2022) |
| Validation error "outside [lo, hi]" | Either a genuine extreme (widen `bounds`) or a unit change at the source (fix the mapping) |
| Check health without the UI | Open `site/data/status.json` or the GitHub Actions run annotations |

## 6. Tests

```bash
make test     # python3 -m unittest discover -s tests -t . -v
```

The tests run offline. They cover the RBA, ABS, FRED and Yahoo parsers, key redaction, the transforms, validation, and the end-to-end "source fails → last good copy kept as stale" path. CI runs them before every refresh.
