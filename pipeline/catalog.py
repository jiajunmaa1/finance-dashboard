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
_YAHOO = {"name": "Yahoo Finance (unofficial, best effort)", "url": "https://finance.yahoo.com/quote/%5EAXVI/"}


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
}

# --------------------------------------------------------------------------- liquidity playbook
# Your quadrant framework. Edit freely: the dashboard renders whatever is here.
# Quadrant = (balance sheet expanding/contracting) x (real policy rate high/low vs threshold).
# `slot` picks the colour (1..4) used for that regime in the quadrant chart and timeline.
PLAYBOOK = {
    "quadrants": {
        "expanding_low": {"name": "High liquidity", "short": "High liq.", "when": "Balance sheet ↑ · real rate low",
                          "allocation": "100%", "favour": "D", "slot": 3},
        "expanding_high": {"name": "Liquidity support, tight rates", "short": "Support", "when": "Balance sheet ↑ · real rate high",
                           "allocation": "0–50%", "favour": "B or C (prefer B)", "slot": 1},
        "contracting_low": {"name": "QT with low rates", "short": "QT", "when": "Balance sheet ↓ · real rate low",
                            "allocation": "0–50%", "favour": "B or C (prefer C)", "slot": 4},
        "contracting_high": {"name": "Low liquidity", "short": "Low liq.", "when": "Balance sheet ↓ · real rate high",
                             "allocation": "0–20%", "favour": "A", "slot": 2},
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
            {"key": "us_fedfunds", "label": "Fed funds (effective)", "compare": "1m", "def": "policy-rate"},
            {"key": "us_cpi_yoy", "label": "CPI inflation, YoY", "compare": "prev", "def": "cpi"},
            {"key": "us_core_pce_yoy", "label": "Core PCE, YoY", "compare": "prev", "def": "core-inflation"},
            {"key": "us_unrate", "label": "Unemployment rate", "compare": "prev", "def": "unemployment"},
            {"key": "us_10y", "label": "10-year Treasury", "compare": "1m", "def": "bond-yields"},
            {"key": "us_10y2y", "label": "Curve: 10Y − 2Y", "compare": "1m", "def": "yield-curve"},
            {"key": "us_vix", "label": "VIX", "compare": "1m", "def": "vix"},
            {"key": "us_hy_oas", "label": "High-yield spread", "compare": "1m", "def": "credit-spreads"},
            {"key": "us_bs_yoy", "label": "Fed balance sheet, YoY", "compare": "1m", "def": "balance-sheet"},
        ],
        "charts": [
            {"id": "us-regime", "type": "quadrant", "group": "liquidity", "def": "liquidity-quadrant",
             "title": "Liquidity regime",
             "subtitle": "Fed balance sheet growth vs real policy rate. Each dot is a month; the ringed dot is the latest.",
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
            {"key": "au_cash", "label": "RBA cash rate target", "compare": "1m", "def": "policy-rate"},
            {"key": "au_bab6_gap", "label": "6m bank bill − cash", "compare": "1m", "def": "market-implied"},
            {"key": "au_cpi_yoy", "label": "CPI inflation, YoY", "compare": "prev", "def": "cpi"},
            {"key": "au_tm_yoy", "label": "Trimmed mean, YoY", "compare": "prev", "def": "core-inflation"},
            {"key": "au_unrate", "label": "Unemployment rate", "compare": "prev", "def": "unemployment"},
            {"key": "au_10y", "label": "10-year AGS", "compare": "1m", "def": "bond-yields"},
            {"key": "au_avix", "label": "A-VIX", "compare": "1m", "def": "vix"},
            {"key": "au_bbb5_spread", "label": "BBB 5Y spread", "compare": "prev", "def": "bbb-spreads"},
            {"key": "au_bs_yoy", "label": "RBA balance sheet, YoY", "compare": "1m", "def": "balance-sheet"},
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
