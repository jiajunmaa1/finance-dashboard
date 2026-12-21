"""Reserve Bank of Australia statistical tables (CSV) adapter.

Tables: https://www.rba.gov.au/statistics/tables/
Each CSV has a metadata header block (Title, Frequency, Units, Series ID, ...)
followed by rows of `date, value, value, ...`. No API key required.
"""
from __future__ import annotations

import csv
import io
from datetime import datetime

from ..http import FetchError, get

URL = "https://www.rba.gov.au/statistics/tables/csv/{table}-data.csv"
_DATE_FORMATS = ("%d-%b-%Y", "%d/%m/%Y", "%d-%b-%y", "%Y-%m-%d")
_tables: dict[str, dict[str, list[tuple[str, float]]]] = {}


def parse_date(text: str) -> str | None:
    text = text.strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def parse_table(raw: str) -> dict[str, list[tuple[str, float]]]:
    rows = list(csv.reader(io.StringIO(raw)))
    series_ids: list[str] | None = None
    out: dict[str, list[tuple[str, float]]] = {}
    for row in rows:
        if not row:
            continue
        if row[0].strip() == "Series ID":
            series_ids = [s.strip() for s in row[1:]]
            out = {sid: [] for sid in series_ids if sid}
            continue
        if series_ids is None:
            continue
        date = parse_date(row[0])
        if date is None:
            continue
        for sid, cell in zip(series_ids, row[1:]):
            cell = cell.strip()
            if not sid or not cell:
                continue
            try:
                out[sid].append((date, float(cell)))
            except ValueError:
                continue
    if series_ids is None:
        raise FetchError("RBA table has no 'Series ID' header row (format changed?)")
    return {sid: sorted(points) for sid, points in out.items()}


def table(table_id: str) -> dict[str, list[tuple[str, float]]]:
    if table_id not in _tables:
        raw = get(URL.format(table=table_id)).decode("utf-8-sig", errors="replace")
        _tables[table_id] = parse_table(raw)
    return _tables[table_id]


def fetch(table_id: str, series_id: str) -> list[tuple[str, float]]:
    data = table(table_id)
    if series_id not in data:
        raise FetchError(f"Series {series_id} not found in RBA table {table_id}")
    return data[series_id]
