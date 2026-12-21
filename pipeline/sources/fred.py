"""Federal Reserve Bank of St. Louis (FRED) API adapter.

Docs: https://fred.stlouisfed.org/docs/api/fred/series_observations.html
Requires a free API key in the FRED_API_KEY environment variable.
"""
from __future__ import annotations

import json
import os
import time
from urllib.parse import urlencode

from ..http import FetchError, get

BASE_URL = "https://api.stlouisfed.org/fred/series/observations"
_MIN_INTERVAL = 0.6  # seconds between calls; FRED allows ~120 requests/minute
_last_call = 0.0


class MissingKeyError(FetchError):
    pass


def fetch(series_id: str, *, start: str = "2000-01-01", units: str = "lin") -> list[tuple[str, float]]:
    api_key = os.environ.get("FRED_API_KEY", "").strip()
    if not api_key:
        raise MissingKeyError("FRED_API_KEY is not set")

    global _last_call
    wait = _MIN_INTERVAL - (time.monotonic() - _last_call)
    if wait > 0:
        time.sleep(wait)
    _last_call = time.monotonic()

    params = {
        "series_id": series_id,
        "api_key": api_key,
        "file_type": "json",
        "observation_start": start,
        "units": units,
    }
    payload = json.loads(get(f"{BASE_URL}?{urlencode(params)}"))
    return parse(payload)


def parse(payload: dict) -> list[tuple[str, float]]:
    out = []
    for obs in payload.get("observations", []):
        value = obs.get("value", ".")
        if value in (".", "", None):
            continue  # FRED uses "." for missing observations
        out.append((obs["date"], float(value)))
    return sorted(out)
