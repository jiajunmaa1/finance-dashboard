"""Single source of truth: which series to fetch and how each page lays them out.

To add an indicator: add an entry to SERIES, then reference its key from a chart
or tile in PAGES. The front end is generic and renders whatever the bundle holds.
"""
from __future__ import annotations

START_DATE = "2000-01-01"  # history kept for every series

RATE = (-2.0, 25.0)
INFL = (-5.0, 25.0)
UNEMP = (0.0, 30.0)
SPREAD = (-5.0, 30.0)
VOL = (3.0, 150.0)
BS_GROWTH = (-90.0, 500.0)  # balance sheet YoY %; RBA's grew >200% in 2020-21

_FRED = {"name": "FRED, Federal Reserve Bank of St. Louis", "url": "https://fred.stlouisfed.org/series/{id}"}
_RBA = {"name": "RBA table {table}", "url": "https://www.rba.gov.au/statistics/tables/"}
_ABS = {"name": "ABS Data API", "url": "https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/consumer-price-index-australia"}
_YAHOO = {"name": "Yahoo Finance / FT Markets", "url": "https://markets.ft.com/data/indices/tearsheet/historical?s=XVI:ASX"}


def fred(series_id, label, freq, bounds, units="lin", unit="%", post=None, publish=True, scale=None):
    return {"source": "fred", "id": series_id, "units": units, "label": label, "frequency": freq,
            "bounds": bounds, "unit": unit, "post": post, "publish": publish, "scale": scale}


def rba(table, series_id, label, freq, bounds, unit="%", publish=True, scale=None):
    return {"source": "rba", "table": table, "id": series_id, "label": label, "frequency": freq,
            "bounds": bounds, "unit": unit, "publish": publish, "scale": scale}


def abs_(flow, key, label, freq, bounds, unit="%", publish=True):
    return {"source": "abs", "flow": flow, "id": key, "label": label, "frequency": freq,
            "bounds": bounds, "unit": unit, "publish": publish}


def derived(op, inputs, label, freq, bounds, unit="%", **kwargs):
    return {"source": "derived", "op": op, "inputs": inputs, "label": label, "frequency": freq,
            "bounds": bounds, "unit": unit, "kwargs": kwargs, "publish": True}


SERIES: dict[str, dict] = {
    # ----------------------------------------------------------------- United States
    "us_fedfunds": fred("DFF", "Effective fed funds rate", "Daily", RATE),
    "us_target_upper": fred("DFEDTARU", "Target range – upper", "Daily", RATE),
    "us_target_lower": fred("DFEDTARL", "Target range – lower", "Daily", RATE),
    "us_fomc_median": fred("FEDTARMD", "FOMC median projection", "Annual projection", RATE, post="year_end"),
    "us_fomc_lr": fred("FEDTARMDLR", "FOMC longer-run median", "Projection", RATE),
    "us_cpi_yoy": fred("CPIAUCSL", "Headline CPI, YoY", "Monthly", INFL, units="pc1"),
    "us_core_cpi_yoy": fred("CPILFESL", "Core CPI, YoY", "Monthly", INFL, units="pc1"),
    "us_core_pce_yoy": fred("PCEPILFE", "Core PCE, YoY", "Monthly", INFL, units="pc1"),
    "us_core_pce_proj": fred("JCXFEMD", "Core PCE projection (FOMC)", "Annual projection", INFL, post="year_end"),
    "us_unrate": fred("UNRATE", "Unemployment rate", "Monthly", UNEMP),
    "us_unrate_proj": fred("UNRATEMD", "FOMC median projection", "Annual projection", UNEMP, post="year_end"),
    "us_3m": fred("DGS3MO", "3-month", "Daily", RATE),
    "us_2y": fred("DGS2", "2-year", "Daily", RATE),
    "us_10y": fred("DGS10", "10-year", "Daily", RATE),
    "us_30y": fred("DGS30", "30-year", "Daily", RATE),
    "us_10y2y": fred("T10Y2Y", "10Y − 2Y", "Daily", SPREAD, unit="pp"),
    "us_10y3m": fred("T10Y3M", "10Y − 3M", "Daily", SPREAD, unit="pp"),
    "us_vix": fred("VIXCLS", "CBOE VIX", "Daily", VOL, unit="index"),
    "us_hy_oas": fred("BAMLH0A0HYM2", "High yield (junk) OAS", "Daily", SPREAD, unit="pp"),
    "us_ig_oas": fred("BAMLC0A0CM", "Investment grade OAS", "Daily", SPREAD, unit="pp"),
    "us_recession": fred("USREC", "NBER recession indicator", "Monthly", (0, 1), unit="flag", publish=False),
    "us_fedfunds_m": fred("FEDFUNDS", "Fed funds (monthly average)", "Monthly", RATE, publish=False),
    "us_bs": fred("WALCL", "Fed total assets", "Weekly", (0.3, 20), unit="$tn", scale=1e-6),  # $m -> $tn
    # ----------------------------------------------------------------- Australia
    "au_cash_daily": rba("f1", "FIRMMCRTD", "Cash rate target (daily)", "Daily", RATE, publish=False),
    "au_cash_monthly": rba("f1.1", "FIRMMCRT", "Cash rate target (monthly)", "Monthly", RATE, publish=False),
    # RBA discontinued its OIS series in Dec 2022; bank bill (BAB/NCD) rates are the live proxy
    "au_bab_1m": rba("f1", "FIRMMBAB30D", "1-month bank bill", "Daily", RATE),
    "au_bab_3m": rba("f1", "FIRMMBAB90D", "3-month bank bill", "Daily", RATE),
    "au_bab_6m": rba("f1", "FIRMMBAB180D", "6-month bank bill", "Daily", RATE),
    "au_cpi_q": rba("g1", "GCPIAGYP", "Headline CPI, YoY (quarterly)", "Quarterly", INFL, publish=False),
    "au_tm_q": rba("g1", "GCPIOCPMTMYP", "Trimmed mean, YoY (quarterly)", "Quarterly", INFL, publish=False),
    "au_cpi_m": abs_("CPI,2.0.0", "3.10001.10.50.M", "Headline CPI, YoY (monthly)", "Monthly", INFL, publish=False),
    "au_tm_m": abs_("CPI,2.0.0", "3.999902.20.50.M", "Trimmed mean, YoY (monthly)", "Monthly", INFL, publish=False),
    "au_unrate": rba("h5", "GLFSURSA", "Unemployment rate (SA)", "Monthly", UNEMP),
    "au_unrate_trend": rba("h5", "GLFSURTR", "Unemployment rate (trend)", "Monthly", UNEMP),
    "au_2y": rba("f2", "FCMYGBAG2D", "2-year", "Daily", RATE),
    "au_3y": rba("f2", "FCMYGBAG3D", "3-year", "Daily", RATE),
    "au_5y": rba("f2", "FCMYGBAG5D", "5-year", "Daily", RATE),
    "au_10y": rba("f2", "FCMYGBAG10D", "10-year", "Daily", RATE),
    "au_ags5_m": rba("f2.1", "FCMYGBAG5", "AGS 5-year (monthly)", "Monthly", RATE, publish=False),
    "au_ags10_m": rba("f2.1", "FCMYGBAG10", "AGS 10-year (monthly)", "Monthly", RATE, publish=False),
    "au_bbb5_yield": rba("f3", "FNFYBBB5M", "BBB NFC 5-year yield", "Monthly", RATE, publish=False),
    "au_bbb10_yield": rba("f3", "FNFYBBB10M", "BBB NFC 10-year yield", "Monthly", RATE, publish=False),
    "au_a5_yield": rba("f3", "FNFYA5M", "A NFC 5-year yield", "Monthly", RATE, publish=False),
    "au_bs": rba("a1", "ARBAATAW", "RBA total assets", "Weekly", (10, 2000), unit="$bn", scale=1e-3),  # $m -> $bn
    "au_avix": {"source": "yahoo", "id": "^AXVI", "label": "S&P/ASX 200 VIX", "frequency": "Daily",
                "bounds": VOL, "unit": "index", "publish": True},
    # ----------------------------------------------------------------- Global (not country-specific)
    # EIA spot prices reach FRED about a week late, hence "Daily (lagged)" (wider overdue allowance).
    "gl_brent": fred("DCOILBRENTEU", "Brent crude", "Daily (lagged)", (5, 300), unit="usd"),
    "gl_wti": fred("DCOILWTICO", "WTI crude", "Daily (lagged)", (-50, 300), unit="usd"),  # went negative Apr 2020
    "gl_henry_hub": fred("DHHNGSP", "Henry Hub natural gas", "Daily (lagged)", (0, 60), unit="usd"),
    "gl_ovx": fred("OVXCLS", "CBOE crude oil volatility (OVX)", "Daily", (3, 400), unit="index"),  # 325 in Apr 2020
    "gl_copper": fred("PCOPPUSDM", "Copper (IMF benchmark)", "Monthly", (500, 50000), unit="usd"),
    "gl_usd": fred("DTWEXBGS", "Broad US dollar index", "Daily", (50, 250), unit="index"),
    "gl_epu": fred("GEPUCURRENT", "Global economic policy uncertainty", "Monthly", (0, 2000), unit="index"),
    # RBA index of commodity prices, US$ terms (2024/25 = 100). Weighted by Australia's export mix.
    "gl_cp_all": rba("i2", "GRCPAIUSD", "All commodities", "Monthly", (1, 1000), unit="index"),
    "gl_cp_bulk": rba("i2", "GRCPBCUSD", "Bulk (iron ore, coal, LNG)", "Monthly", (1, 1000), unit="index"),
    "gl_cp_metals": rba("i2", "GRCPBMUSD", "Base metals", "Monthly", (1, 1000), unit="index"),
    "gl_cp_rural": rba("i2", "GRCPRCUSD", "Rural", "Monthly", (1, 1000), unit="index"),
    # ----------------------------------------------------------------- Derived (computed after fetch)
    "au_cash": derived("stitch", ["au_cash_monthly", "au_cash_daily"], "Cash rate target", "Daily", RATE),
    "au_cpi_yoy": derived("stitch", ["au_cpi_q", "au_cpi_m"], "Headline CPI, YoY", "Quarterly → monthly", INFL),
    "au_tm_yoy": derived("stitch", ["au_tm_q", "au_tm_m"], "Trimmed mean CPI, YoY", "Quarterly → monthly", INFL),
    "au_10y2y": derived("spread", ["au_10y", "au_2y"], "10Y − 2Y", "Daily", SPREAD, unit="pp"),
    "au_bab6_gap": derived("spread", ["au_bab_6m", "au_cash_daily"], "6-month bank bill − cash rate", "Daily",
                           (-5, 5), unit="pp"),
    "au_bbb5_spread": derived("spread", ["au_bbb5_yield", "au_ags5_m"], "BBB 5-year spread to AGS", "Monthly",
                              SPREAD, unit="pp", align="month"),
    "au_bbb10_spread": derived("spread", ["au_bbb10_yield", "au_ags10_m"], "BBB 10-year spread to AGS", "Monthly",
                               SPREAD, unit="pp", align="month"),
    "au_a5_spread": derived("spread", ["au_a5_yield", "au_ags5_m"], "A 5-year spread to AGS", "Monthly",
                            SPREAD, unit="pp", align="month"),
    # Liquidity regime inputs. Real policy rate = policy rate − latest core inflation print (as-of join).
    "us_real_rate": derived("asof_spread", ["us_fedfunds_m", "us_core_pce_yoy"],
                            "Real fed funds rate (− core PCE)", "Monthly", (-15, 15)),
    "us_bs_yoy": derived("yoy", ["us_bs"], "Fed balance sheet, YoY change (4-wk avg)", "Weekly", BS_GROWTH,
                         smooth=4),
    "au_bs_yoy": derived("yoy", ["au_bs"], "RBA balance sheet, YoY change (4-wk avg)", "Weekly", BS_GROWTH,
                         smooth=4),
    "gl_brent_wti": derived("spread", ["gl_brent", "gl_wti"], "Brent − WTI", "Daily (lagged)", (-30, 60),
                            unit="usd"),
    "gl_cp_all_yoy": derived("yoy", ["gl_cp_all"], "Commodity prices, YoY (RBA index, US$)", "Monthly",
                             (-90, 500)),
}

# --------------------------------------------------------------------------- liquidity playbook
# Quadrant = (balance sheet expanding/contracting) x (real policy rate high/low vs threshold).
# `slot` picks the colour (1..4) used for that regime in the quadrant chart and timeline.
PLAYBOOK = {
    "quadrants": {
        "expanding_low": {"name": "High liquidity", "short": "High liq.", "when": "Balance sheet ↑ · real rate low",
                          "slot": 3},
        "expanding_high": {"name": "Liquidity support, tight rates", "short": "Support", "when": "Balance sheet ↑ · real rate high",
                           "slot": 1},
        "contracting_low": {"name": "QT with low rates", "short": "QT", "when": "Balance sheet ↓ · real rate low",
                            "slot": 4},
        "contracting_high": {"name": "Low liquidity", "short": "Low liq.", "when": "Balance sheet ↓ · real rate high",
                             "slot": 2},
    },
    "thresholds": [0.0, 0.5, 1.0, 1.5, 2.0],  # choices offered in the UI for "high" real rate
}

# Chart/series "slot" picks the categorical colour (1..4). Colour follows the
# entity: a projection uses the same slot as the actual series it projects.
PAGES: dict[str, dict] = {
    "us": {
        "title": "United States",
        "recessions": "us_recession",
        "tiles": [
            {"key": "us_fedfunds", "label": "Fed funds (effective)", "compare": "1m", "def": "policy-rate",
             "desc": "Effective Federal Funds Rate: the volume-weighted median rate banks charge each other for "
                     "overnight unsecured loans of reserves, published daily by the New York Fed. The Fed steers it "
                     "inside the FOMC's target range; it is the anchor for all other US short-term rates."},
            {"key": "us_cpi_yoy", "label": "CPI inflation, YoY", "compare": "prev", "def": "cpi",
             "desc": "Consumer Price Index for All Urban Consumers (BLS): the price of a fixed basket of goods and "
                     "services bought by households, compared with the same month a year earlier. The headline "
                     "measure includes volatile food and energy prices."},
            {"key": "us_core_pce_yoy", "label": "Core PCE, YoY", "compare": "prev", "def": "core-inflation",
             "desc": "Personal Consumption Expenditures price index excluding food and energy (BEA), year-on-year. "
                     "Broader than CPI and re-weights as spending shifts. This is the inflation gauge the Fed "
                     "targets at 2%."},
            {"key": "us_unrate", "label": "Unemployment rate", "compare": "prev", "def": "unemployment",
             "desc": "Share of the labour force without a job but actively looking (BLS household survey, "
                     "seasonally adjusted, released on the first Friday of each month). Low and stable means a tight "
                     "labour market; a rise of 0.5pp or more from the recent low has historically signalled recession."},
            {"key": "us_10y", "label": "10-year Treasury", "compare": "1m", "def": "bond-yields",
             "desc": "Yield on 10-year US government debt at constant maturity (US Treasury, daily). Reflects "
                     "expected future policy rates plus a term premium, and is the benchmark for mortgages, "
                     "corporate borrowing and equity valuations worldwide."},
            {"key": "us_10y2y", "label": "Curve: 10Y − 2Y", "compare": "1m", "def": "yield-curve",
             "desc": "10-year Treasury yield minus 2-year yield, in percentage points. Positive is a normal upward "
                     "slope. Below zero (inverted) means markets expect rate cuts ahead; inversions have preceded "
                     "every US recession since the 1970s, usually by 6 to 24 months."},
            {"key": "us_vix", "label": "VIX", "compare": "1m", "def": "vix",
             "desc": "CBOE Volatility Index: the market's expectation of S&P 500 volatility over the next 30 days, "
                     "calculated from the prices of a wide strip of S&P 500 index options. Around 12 to 20 is calm, "
                     "above 20 is elevated, and above 30 signals market stress."},
            {"key": "us_hy_oas", "label": "High-yield spread", "compare": "1m", "def": "credit-spreads",
             "desc": "ICE BofA US High Yield option-adjusted spread: the extra yield investors demand to hold "
                     "sub-investment-grade (junk) corporate bonds instead of Treasuries. Widening means rising default "
                     "fears and tighter credit; very tight spreads mean investors are complacent."},
            {"key": "us_bs_yoy", "label": "Fed balance sheet, YoY", "compare": "1m", "def": "balance-sheet",
             "desc": "Year-on-year change in the Federal Reserve's total assets (H.4.1 release, weekly; four-week "
                     "average). Positive means quantitative easing (adding liquidity); negative means quantitative "
                     "tightening (draining it). Forms the y-axis of the liquidity regime chart."},
        ],
        "charts": [
            {"id": "us-regime", "type": "quadrant", "group": "liquidity", "def": "liquidity-quadrant",
             "title": "Liquidity regime",
             "subtitle": "Fed balance sheet growth vs real policy rate. Each dot is a month. Select a month on the timeline to move the ring.",
             "x": {"key": "us_real_rate", "label": "Real policy rate (fed funds − core PCE), %", "threshold": 1.0},
             "y": {"key": "us_bs_yoy", "label": "Fed balance sheet, YoY %", "threshold": 0.0}},
            {"id": "us-balance-sheet", "group": "liquidity", "def": "balance-sheet",
             "title": "Fed balance sheet", "subtitle": "Total assets, US$ trillion (weekly)", "unit": "$tn",
             "series": [{"key": "us_bs", "slot": 1}]},
            {"id": "us-policy", "group": "policy", "def": "fomc-projections",
             "title": "Fed funds rate vs FOMC projections",
             "subtitle": "Effective rate and target range; dots are the latest FOMC median projection for each year-end",
             "unit": "%",
             "bands": [{"lower": "us_target_lower", "upper": "us_target_upper", "label": "Target range"}],
             "series": [{"key": "us_fedfunds", "slot": 1, "style": "step"},
                        {"key": "us_fomc_median", "slot": 2, "style": "projection"}],
             "refSeries": [{"key": "us_fomc_lr", "label": "Longer-run (neutral) median"}]},
            {"id": "us-inflation", "group": "inflation", "def": "cpi",
             "title": "Inflation", "subtitle": "Year-on-year % change; dashed dots are FOMC core PCE projections",
             "unit": "%", "refLines": [{"y": 2, "label": "Fed 2% target (PCE)"}],
             "series": [{"key": "us_cpi_yoy", "slot": 1}, {"key": "us_core_cpi_yoy", "slot": 2},
                        {"key": "us_core_pce_yoy", "slot": 3},
                        {"key": "us_core_pce_proj", "slot": 3, "style": "projection"}]},
            {"id": "us-unemployment", "group": "inflation", "def": "unemployment",
             "title": "Unemployment rate vs FOMC projection", "subtitle": "Seasonally adjusted, % of labour force",
             "unit": "%",
             "series": [{"key": "us_unrate", "slot": 1},
                        {"key": "us_unrate_proj", "slot": 1, "style": "projection"}]},
            {"id": "us-yields", "group": "bonds", "def": "bond-yields",
             "title": "Treasury yields", "subtitle": "Constant-maturity yields, % p.a.", "unit": "%",
             "series": [{"key": "us_3m", "slot": 1}, {"key": "us_2y", "slot": 2},
                        {"key": "us_10y", "slot": 3}, {"key": "us_30y", "slot": 4}]},
            {"id": "us-curve", "group": "bonds", "def": "yield-curve",
             "title": "Yield curve slope", "subtitle": "Below zero = inverted curve", "unit": "pp",
             "refLines": [{"y": 0, "label": "Inversion"}],
             "series": [{"key": "us_10y2y", "slot": 1}, {"key": "us_10y3m", "slot": 2}]},
            {"id": "us-vix", "group": "risk", "def": "vix",
             "title": "VIX – equity volatility", "subtitle": "Implied 30-day volatility of the S&P 500",
             "unit": "index", "refLines": [{"y": 20, "label": "20 (elevated)"}, {"y": 30, "label": "30 (stress)"}],
             "series": [{"key": "us_vix", "slot": 1}]},
            {"id": "us-credit", "group": "risk", "def": "credit-spreads",
             "title": "Corporate credit spreads", "subtitle": "ICE BofA option-adjusted spread over Treasuries",
             "unit": "pp",
             "series": [{"key": "us_hy_oas", "slot": 1}, {"key": "us_ig_oas", "slot": 2}]},
        ],
    },
    "au": {
        "title": "Australia",
        "recessions": None,
        "tiles": [
            {"key": "au_cash", "label": "RBA cash rate target", "compare": "1m", "def": "policy-rate",
             "desc": "The Reserve Bank of Australia's target for the overnight interbank cash rate, set by the "
                     "Monetary Policy Board at eight meetings a year. Most Australian mortgages are variable, so "
                     "changes pass through to households faster than in the US."},
            {"key": "au_bab6_gap", "label": "6m bank bill − cash", "compare": "1m", "def": "market-implied",
             "desc": "6-month bank accepted bill yield minus the cash rate target (RBA table F1). A rough market "
                     "read of where rates are heading: positive suggests hikes are priced over the next six months, "
                     "negative suggests cuts. Includes a small bank credit premium, so read changes more than levels."},
            {"key": "au_cpi_yoy", "label": "CPI inflation, YoY", "compare": "prev", "def": "cpi",
             "desc": "Headline Consumer Price Index (ABS), year-on-year. Quarterly history is joined to the complete "
                     "monthly CPI published since 2025. Includes volatile items like fuel, travel and the timing of "
                     "government energy rebates."},
            {"key": "au_tm_yoy", "label": "Trimmed mean, YoY", "compare": "prev", "def": "core-inflation",
             "desc": "ABS trimmed mean CPI: each period it drops the 15% of items with the largest price rises and "
                     "the 15% with the largest falls, then averages the rest. This is the RBA's preferred underlying "
                     "inflation measure, against a 2 to 3% target band."},
            {"key": "au_unrate", "label": "Unemployment rate", "compare": "prev", "def": "unemployment",
             "desc": "Share of the labour force without a job but actively looking (ABS Labour Force survey, "
                     "seasonally adjusted, monthly). The RBA weighs it against its estimate of full employment, "
                     "roughly 4 to 4.5%."},
            {"key": "au_10y", "label": "10-year AGS", "compare": "1m", "def": "bond-yields",
             "desc": "Yield on 10-year Australian Commonwealth Government Securities (RBA table F2, daily). Tracks "
                     "US Treasuries closely, plus local growth and inflation expectations; the spread to the US "
                     "10-year affects the Australian dollar."},
            {"key": "au_avix", "label": "A-VIX", "compare": "1m", "def": "vix",
             "desc": "S&P/ASX 200 VIX: expected volatility of the ASX 200 over the next 30 days, calculated from "
                     "the prices of ASX 200 index (XJO) options using the same method as the US VIX. It usually sits "
                     "a little below the VIX; spikes above 25 signal market stress."},
            {"key": "au_bbb5_spread", "label": "BBB 5Y spread", "compare": "prev", "def": "bbb-spreads",
             "desc": "Yield on 5-year BBB-rated Australian non-financial corporate bonds minus the 5-year government "
                     "bond yield (RBA tables F3 and F2.1, monthly). BBB is the lowest investment-grade rating, and "
                     "Australia has little local junk-bond market, so this is the nearest proxy for credit stress."},
            {"key": "au_bs_yoy", "label": "RBA balance sheet, YoY", "compare": "1m", "def": "balance-sheet",
             "desc": "Year-on-year change in the Reserve Bank's total assets (RBA table A1, weekly; four-week "
                     "average). Rose with bond buying and the Term Funding Facility in 2020 and 2021, then shrank as "
                     "those ran off. It is largely passive now and is not an active policy tool."},
        ],
        "charts": [
            {"id": "au-balance-sheet", "group": "liquidity", "def": "balance-sheet",
             "title": "RBA balance sheet", "subtitle": "Total assets, A$ billion (weekly)", "unit": "$bn",
             "series": [{"key": "au_bs", "slot": 1}]},
            {"id": "au-policy", "group": "policy", "def": "market-implied",
             "title": "Cash rate vs market-implied path",
             "subtitle": "Bank bill rates well above the cash rate signal expected hikes; below signals cuts",
             "unit": "%",
             "series": [{"key": "au_cash", "slot": 1, "style": "step"}, {"key": "au_bab_1m", "slot": 2},
                        {"key": "au_bab_3m", "slot": 3}, {"key": "au_bab_6m", "slot": 4}]},
            {"id": "au-inflation", "group": "inflation", "def": "cpi",
             "title": "Inflation", "subtitle": "Year-on-year % change; quarterly history, monthly CPI from 2025",
             "unit": "%", "refAreas": [{"from": 2, "to": 3, "label": "RBA 2–3% target band"}],
             "series": [{"key": "au_cpi_yoy", "slot": 1}, {"key": "au_tm_yoy", "slot": 2}]},
            {"id": "au-unemployment", "group": "inflation", "def": "unemployment",
             "title": "Unemployment rate", "subtitle": "% of labour force", "unit": "%",
             "series": [{"key": "au_unrate", "slot": 1}, {"key": "au_unrate_trend", "slot": 2}]},
            {"id": "au-yields", "group": "bonds", "def": "bond-yields",
             "title": "Australian Government bond yields", "subtitle": "Interpolated benchmark yields, % p.a.",
             "unit": "%",
             "series": [{"key": "au_2y", "slot": 1}, {"key": "au_3y", "slot": 2},
                        {"key": "au_5y", "slot": 3}, {"key": "au_10y", "slot": 4}]},
            {"id": "au-curve", "group": "bonds", "def": "yield-curve",
             "title": "Yield curve slope", "subtitle": "Below zero = inverted curve", "unit": "pp",
             "refLines": [{"y": 0, "label": "Inversion"}],
             "series": [{"key": "au_10y2y", "slot": 1}]},
            {"id": "au-vix", "group": "risk", "def": "vix",
             "title": "Equity volatility", "subtitle": "A-VIX (ASX 200 implied vol) with the US VIX for reference",
             "unit": "index", "refLines": [{"y": 20, "label": "20 (elevated)"}],
             "series": [{"key": "au_avix", "slot": 1}, {"key": "us_vix", "slot": 2}]},
            {"id": "au-credit", "group": "risk", "def": "bbb-spreads",
             "title": "Corporate bond spreads", "subtitle": "Non-financial corporate yields minus AGS of similar tenor",
             "unit": "pp",
             "series": [{"key": "au_bbb5_spread", "slot": 1}, {"key": "au_bbb10_spread", "slot": 2},
                        {"key": "au_a5_spread", "slot": 3}]},
        ],
    },
    "gl": {
        "title": "Global",
        "recessions": None,
        # Prices have no "good" direction, so their tile deltas are not coloured (tone: neutral).
        "groups": [
            {"id": "energy", "label": "Energy"},
            {"id": "commodities", "label": "Metals & commodities"},
            {"id": "dollar", "label": "US dollar"},
            {"id": "uncertainty", "label": "Uncertainty"},
        ],
        "tiles": [
            {"key": "gl_brent", "label": "Brent crude", "compare": "1m", "def": "oil", "tone": "neutral",
             "desc": "Spot price of Brent crude oil, US$ per barrel (US Energy Information Administration via "
                     "FRED, about a week behind). Brent is the North Sea benchmark used to price roughly two-thirds "
                     "of the world's oil, including most crude bought in Asia and Australia."},
            {"key": "gl_wti", "label": "WTI crude", "compare": "1m", "def": "oil", "tone": "neutral",
             "desc": "Spot price of West Texas Intermediate crude at Cushing, Oklahoma, US$ per barrel (EIA via FRED). "
                     "The US benchmark. It usually trades a few dollars below Brent; the gap widens when US supply "
                     "is plentiful or export routes are constrained."},
            {"key": "gl_ovx", "label": "Oil volatility (OVX)", "compare": "1m", "def": "oil-volatility",
             "desc": "CBOE Crude Oil Volatility Index: the market's expectation of oil price volatility over the "
                     "next 30 days, calculated from options on the United States Oil Fund (USO) using the VIX "
                     "method. Typically 25 to 40; spikes come with supply shocks and demand collapses."},
            {"key": "gl_henry_hub", "label": "Henry Hub gas", "compare": "1m", "def": "natural-gas", "tone": "neutral",
             "desc": "Spot price of natural gas at the Henry Hub in Louisiana, US$ per million BTU (EIA via FRED). "
                     "The US benchmark. Gas is regional, so it can diverge sharply from Asian LNG prices, which "
                     "matter more for Australian exporters."},
            {"key": "gl_copper", "label": "Copper", "compare": "prev", "def": "copper", "tone": "neutral",
             "desc": "IMF benchmark price of copper, US$ per tonne, monthly average. Used in construction, power "
                     "grids, electronics and electric vehicles, so it tends to rise and fall with global "
                     "industrial activity and Chinese demand."},
            {"key": "gl_cp_all_yoy", "label": "Commodity prices, YoY", "compare": "prev", "def": "commodity-index",
             "tone": "neutral",
             "desc": "Year-on-year change in the RBA's index of commodity prices in US$ terms (table I2). Weighted by "
                     "Australia's export mix, so iron ore, coal and LNG dominate. Rising prices lift Australia's "
                     "terms of trade, national income and usually the Australian dollar."},
            {"key": "gl_usd", "label": "Broad US dollar", "compare": "1m", "def": "us-dollar", "tone": "neutral",
             "desc": "Federal Reserve Nominal Broad Dollar Index: the US dollar against a trade-weighted basket of "
                     "26 currencies (January 2006 = 100). A rising dollar tightens financial conditions worldwide, "
                     "because so much global debt and trade is priced in dollars."},
            {"key": "gl_epu", "label": "Policy uncertainty", "compare": "prev", "def": "policy-uncertainty",
             "desc": "Global Economic Policy Uncertainty Index (Baker, Bloom and Davis): a GDP-weighted average of "
                     "20 national indices built from how often newspapers mention economy, policy and uncertainty "
                     "together. Around 100 was normal before 2016; spikes come with trade wars, pandemics and "
                     "elections."},
        ],
        "charts": [
            {"id": "gl-oil", "group": "energy", "def": "oil",
             "title": "Crude oil", "subtitle": "Spot prices, US$ per barrel (daily, about a week behind)", "unit": "usd",
             "series": [{"key": "gl_brent", "slot": 1}, {"key": "gl_wti", "slot": 2}]},
            {"id": "gl-brent-wti", "group": "energy", "def": "oil",
             "title": "Brent − WTI spread", "subtitle": "US$ per barrel; above zero = Brent premium", "unit": "usd",
             "refLines": [{"y": 0, "label": "Parity"}],
             "series": [{"key": "gl_brent_wti", "slot": 1}]},
            {"id": "gl-ovx", "group": "energy", "def": "oil-volatility",
             "title": "Oil volatility (OVX)", "subtitle": "Implied 30-day volatility of crude oil",
             "unit": "index", "refLines": [{"y": 50, "label": "50 (stress)"}],
             "series": [{"key": "gl_ovx", "slot": 1}]},
            {"id": "gl-gas", "group": "energy", "def": "natural-gas",
             "title": "Natural gas (Henry Hub)", "subtitle": "Spot price, US$ per million BTU (daily)", "unit": "usd",
             "series": [{"key": "gl_henry_hub", "slot": 1}]},
            {"id": "gl-commodities", "group": "commodities", "def": "commodity-index",
             "title": "Commodity prices (RBA index)",
             "subtitle": "US$ terms, 2024/25 = 100; weighted by Australia's export mix", "unit": "index",
             "refLines": [{"y": 100, "label": "2024/25 average"}],
             "series": [{"key": "gl_cp_all", "slot": 1}, {"key": "gl_cp_bulk", "slot": 2},
                        {"key": "gl_cp_metals", "slot": 3}, {"key": "gl_cp_rural", "slot": 4}]},
            {"id": "gl-copper", "group": "commodities", "def": "copper",
             "title": "Copper", "subtitle": "IMF benchmark price, US$ per tonne (monthly average)", "unit": "usd",
             "series": [{"key": "gl_copper", "slot": 1}]},
            {"id": "gl-usd", "group": "dollar", "def": "us-dollar",
             "title": "Broad US dollar index", "subtitle": "Trade-weighted against 26 currencies, Jan 2006 = 100",
             "unit": "index", "series": [{"key": "gl_usd", "slot": 1}]},
            {"id": "gl-epu", "group": "uncertainty", "def": "policy-uncertainty",
             "title": "Global economic policy uncertainty",
             "subtitle": "News-based index, GDP-weighted across 20 economies (monthly)", "unit": "index",
             "refLines": [{"y": 100, "label": "~ pre-2016 norm"}],
             "series": [{"key": "gl_epu", "slot": 1}]},
        ],
    },
}

GROUPS = [
    {"id": "liquidity", "label": "Liquidity"},
    {"id": "policy", "label": "Policy rates"},
    {"id": "inflation", "label": "Inflation & jobs"},
    {"id": "bonds", "label": "Bonds & curve"},
    {"id": "risk", "label": "Risk & credit"},
]


def source_info(spec: dict) -> dict:
    src = spec["source"]
    if src == "fred":
        return {"name": _FRED["name"], "url": _FRED["url"].format(id=spec["id"])}
    if src == "rba":
        return {"name": _RBA["name"].format(table=spec["table"].upper()), "url": _RBA["url"]}
    if src == "abs":
        return dict(_ABS)
    if src == "yahoo":
        return dict(_YAHOO)
    return {"name": "Derived", "url": ""}
