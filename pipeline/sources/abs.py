"""Australian Bureau of Statistics SDMX Data API adapter.

Docs: https://www.abs.gov.au/about/data-services/application-programming-interfaces-apis/data-api-user-guide
No API key required. We request SDMX-CSV and keep TIME_PERIOD / OBS_VALUE.
"""
from __future__ import annotations

import calendar
import csv
import io

from ..http import FetchError, get

URL = "https://data.api.abs.gov.au/rest/data/ABS,{flow}/{key}?startPeriod={start}&detail=dataonly"


def period_to_date(period: str) -> str:
    """Map an SDMX period to the period-end date (matches RBA convention)."""
    if "-Q" in period:
        year, q = period.split("-Q")
        month = int(q) * 3
    elif len(period) == 7:
        year, month = period.split("-")
        month = int(month)
    elif len(period) == 4:
        year, month = period, 12
    else:
        return period
    last = calendar.monthrange(int(year), month)[1]
    return f"{int(year):04d}-{month:02d}-{last:02d}"


def parse(raw: str) -> list[tuple[str, float]]:
    if raw.strip() == "NoRecordsFound":
        raise FetchError("ABS returned NoRecordsFound (key or dataflow changed?)")
    out = []
    for row in csv.DictReader(io.StringIO(raw)):
        value = (row.get("OBS_VALUE") or "").strip()
        if value:
            out.append((period_to_date(row["TIME_PERIOD"]), float(value)))
    if not out:
        raise FetchError("ABS response contained no observations")
    return sorted(out)


def fetch(flow: str, key: str, *, start: str = "2000-01") -> list[tuple[str, float]]:
    raw = get(URL.format(flow=flow, key=key, start=start), headers={"Accept": "text/csv"}, timeout=120)
    return parse(raw.decode("utf-8-sig", errors="replace"))
