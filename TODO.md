# TODO: actions for you

Things only you can do (accounts, keys, decisions). Tick them off as you go.

## 1. Get the US data working (≈5 min)

- [ ] Create a free FRED API key: <https://fred.stlouisfed.org/docs/api/api_key.html>
- [ ] `cp .env.example .env` and paste the key after `FRED_API_KEY=`
- [ ] Run `make refresh`, then `make serve`, and open <http://localhost:8000>. Check that the US page fills in, including the US liquidity regime card.
- [ ] Note that nothing has been committed yet. Make the first commit when you're happy (`git add -A && git commit`). `.env` and generated data are already git-ignored.

## 2. Publish for free on GitHub Pages (≈10 min)

- [ ] Create a GitHub repository and push this project. It must be **public** for free Pages; a private repo needs a paid plan, or keep running locally.
- [ ] **Settings → Pages → Build and deployment → Source: GitHub Actions**
- [ ] **Settings → Secrets and variables → Actions → New repository secret:** name `FRED_API_KEY`, value = your key
- [ ] **Actions → "Refresh data and deploy" → Run workflow.** Open the Pages URL when it finishes.
- [ ] After the first run, check the run log for warnings. In particular, see whether the **A-VIX** (Yahoo) fetch succeeds from GitHub's servers; it was blocked from this machine.

## 3. Decisions to review

- [ ] **Real-rate threshold for "high" rates** on the US liquidity regime card (default 1.0%, `pipeline/catalog.py` → `x.threshold`). Check how close the latest US reading is to the line once data loads; near the boundary the regime can flip on small revisions.
- [ ] **Your playbook** (`PLAYBOOK` in `pipeline/catalog.py`). Review the allocations against the caveats on the Definitions page (liquidity regime section) and in the reply that came with this change.
- [ ] **US liquidity measure.** Decide whether to add *net liquidity* (Fed assets − Treasury General Account − reverse repo; FRED series `WALCL`, `WTREGEN`, `RRPONTSYD`) as the US y-axis, or as an alternative selectable in the card.
- [ ] **Optional backtest.** Decide whether you want historical index returns by regime (e.g. Nasdaq Composite from FRED `NASDAQCOM` for the US) to test whether the playbook actually worked.

## 4. Ongoing (occasional)

- [ ] Every few weeks, glance at the dashboard header badge or `site/data/status.json`. A **"⏱ Source lagging"** badge usually means a series was discontinued and its ID needs updating in `catalog.py` (this happened with RBA OIS in Dec 2022).
- [ ] GitHub emails you if a scheduled run fails. If every source failed, the previous deployment stays live.
