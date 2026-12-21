# Infrastructure

## Overview

The project is a **static site plus a scheduled batch job**. There are no servers, databases or paid services.

```
                ┌──────────────────────── GitHub Actions (cron, twice daily / manual) ───────────────────────┐
                │                                                                                            │
 FRED API ──┐   │  restore previous data ──► python -m pipeline ──► site/data/*.json ──► upload Pages artifact │
 RBA CSVs ──┼──►│   (actions/cache, or         fetch → validate →     (one bundle per page                     │
 ABS SDMX ──┤   │    seed from live site)      fallback → derive       + status.json)                          │
 Yahoo ─────┘   │                                                                                            │
                └──────────────────────────────────────────────┬─────────────────────────────────────────────┘
                                                               ▼
                                             GitHub Pages (free static hosting, HTTPS, gzip)
                                                               │
                                     browser: index.html / australia.html / definitions.html
                                     dashboard.js fetches data/<page>.json → ECharts (CDN)
```

Running locally uses exactly the same code: `python -m pipeline` writes to `site/data/`, and any static file server serves `site/`.

## Components

| Component | Technology | Notes |
|---|---|---|
| Data pipeline | Python 3.10+, **standard library only** (`urllib`, `csv`, `json`, `zoneinfo`) | No dependencies to install or patch; runs anywhere Python runs |
| Storage | Local JSON files in `site/data/` | `au.json` is ~0.7 MB raw (~0.15 MB gzipped); `us.json` is expected to be a little larger. Plus `status.json`. Well within static-file territory |
| Front end | Plain HTML/CSS/JS + [Apache ECharts 5.5.1](https://echarts.apache.org/) from cdnjs | No build step or framework. One generic renderer (`dashboard.js`) draws any page from its bundle |
| Hosting | GitHub Pages | Free for public repos. Pages from private repos need a paid GitHub plan; otherwise run locally |
| Scheduler | GitHub Actions cron | 21:17 and 08:17 UTC, plus `workflow_dispatch` and on push to `main` |
| Secrets | GitHub Actions secret `FRED_API_KEY`; local `.env` (git-ignored) | Keys are redacted from all logs and status files |
| CI checks | `python -m unittest` before every refresh | Parsers, transforms and the fallback path are tested offline |

## Data flow and storage

1. **Fetch.** Each series is downloaded independently through `pipeline/http.py`, which retries 3× with exponential backoff on timeouts, 429 and 5xx responses. RBA tables are downloaded once per run and shared across their series.
2. **Validate.** Each series must be non-empty, have every value inside sane bounds, and must not have shrunk by more than 50% vs the previous run.
3. **Fallback.** If fetching or validation fails, the series keeps its **last good copy** from the previous bundle and is marked `stale` with the error message. A series that has never succeeded is marked `error`.
4. **Derive.** Computed series (stitched CPI, spreads, curve slope) are built from the fetched inputs. If any input is missing, the derived series falls back to its own last good copy.
5. **Write.** One compact JSON bundle per page holds the layout (charts, tiles), metadata and data. `status.json` summarises the health of every series.

**Where "previous data" comes from:**
- Locally, the existing files in `site/data/`.
- In CI, the `actions/cache` entry saved by the previous run. If GitHub has evicted it (7 days unused), the pipeline seeds from the live site (`SEED_URL` = Pages URL).

Generated data is **not committed** to git, so the repo doesn't grow with every refresh.

## Failure modes

| Failure | Effect | Visible as |
|---|---|---|
| One source down / rate-limited | Other series refresh normally; affected series keep their last values | "⟳ Stale" badge on tile and chart, with the error in its tooltip |
| Source changes format or series ID | Validation fails → last good copy kept | "Stale" badge plus a GitHub Actions warning annotation |
| Source discontinues a series (stops updating) | Data still loads but the newest point gets old | "⏱ Source lagging" badge (age limits: daily 10 days, monthly 80, quarterly 200) plus an Actions warning |
| FRED key missing or invalid | US series unavailable | Banner explaining how to add the key |
| Every series fails | Pipeline exits 2 → workflow fails → the previous deployment stays live | Failed run in Actions (GitHub emails the repo owner) |
| ECharts CDN unreachable | Charts can't render | Error banner on the page |

## Cost and limits

- **Hosting and compute:** $0 on public repos. Each run takes about 1 minute of Actions time (well under the free tier).
- **API quotas:** FRED allows ~120 requests/minute; the pipeline makes ~21 requests, spaced 0.6 s apart. RBA/ABS are plain downloads (~10 per run).
- **Scale:** ~50 series and a few MB of JSON. Moving to SQLite or Parquet would only make sense at roughly 100× this size.

## Security

- No user data, cookies or tracking. The only browser storage is `localStorage` for theme and filter preferences.
- All third-party text is inserted with `textContent`, and tooltip HTML is escaped.
- The FRED key is never written to output files. URLs in error messages pass through `redact()`.
- Workflow permissions are limited to `contents: read`, `pages: write` and `id-token: write`.
