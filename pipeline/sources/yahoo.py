"""Yahoo Finance chart endpoint adapter (best effort).

Used only for the S&P/ASX 200 VIX (^AXVI), which has no official free API.
The endpoint is unofficial and rate limited, so callers must tolerate failure:
the pipeline keeps the previously stored values when this source is down.
"""
from __future__ import annotations

import http.cookiejar
import json
import time
import urllib.request
from datetime import datetime, timezone
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo

from ..http import FetchError, get

HOSTS = ("query1.finance.yahoo.com", "query2.finance.yahoo.com")


def _chart_url(host: str, symbol: str, start: str, crumb: str | None = None) -> str:
    period1 = int(datetime.fromisoformat(start).replace(tzinfo=timezone.utc).timestamp())
    params = {"period1": period1, "period2": int(time.time()), "interval": "1d"}
    if crumb:
        params["crumb"] = crumb
    return f"https://{host}/v8/finance/chart/{quote(symbol)}?{urlencode(params)}"


def parse(payload: dict, tz: str) -> list[tuple[str, float]]:
    result = (payload.get("chart") or {}).get("result") or []
    if not result:
        raise FetchError(f"Yahoo returned no result: {(payload.get('chart') or {}).get('error')}")
    res = result[0]
    stamps = res.get("timestamp") or []
    closes = res["indicators"]["quote"][0].get("close") or []
    zone = ZoneInfo(tz)
    out: dict[str, float] = {}
    for ts, close in zip(stamps, closes):
        if close is None:
            continue
        out[datetime.fromtimestamp(ts, zone).date().isoformat()] = round(float(close), 4)
    return sorted(out.items())


def fetch(symbol: str, *, start: str = "2008-01-01", tz: str = "Australia/Sydney") -> list[tuple[str, float]]:
    errors = []
    # 1) plain request against both hosts
    for host in HOSTS:
        try:
            return parse(json.loads(get(_chart_url(host, symbol, start), retries=2)), tz)
        except (FetchError, ValueError, KeyError) as exc:
            errors.append(str(exc))
    # 2) cookie + crumb handshake (Yahoo sometimes requires it)
    try:
        jar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        try:
            get("https://fc.yahoo.com", opener=opener, retries=1)
        except FetchError:
            pass  # returns 404 but still sets the cookie
        crumb = get(f"https://{HOSTS[1]}/v1/test/getcrumb", opener=opener, retries=2).decode().strip()
        if not crumb or "<" in crumb or " " in crumb:
            raise FetchError("could not obtain Yahoo crumb")
        return parse(json.loads(get(_chart_url(HOSTS[1], symbol, start, crumb), opener=opener, retries=2)), tz)
    except (FetchError, ValueError, KeyError) as exc:
        errors.append(str(exc))
    raise FetchError("Yahoo Finance unavailable: " + " | ".join(errors[-2:]))
