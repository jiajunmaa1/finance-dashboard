"""Pure functions that derive series from other series."""
from __future__ import annotations

from datetime import date, timedelta

Series = list[tuple[str, float]]


def stitch(history: Series, recent: Series) -> Series:
    """Use `recent` where it exists and prepend `history` observations before it.

    Example: quarterly RBA CPI back to 1922, then ABS monthly CPI from 2025.
    """
    if not recent:
        return list(history)
    first_recent = recent[0][0]
    return [p for p in history if p[0] < first_recent] + list(recent)


def spread(a: Series, b: Series, *, align: str = "date", scale: float = 1.0, digits: int = 3) -> Series:
    """a - b, joined on exact date or on calendar month (YYYY-MM)."""
    def key(d: str) -> str:
        return d[:7] if align == "month" else d

    b_map = {key(d): v for d, v in b}
    return [(d, round((v - b_map[key(d)]) * scale, digits)) for d, v in a if key(d) in b_map]


def asof_spread(a: Series, b: Series, *, max_gap_days: int = 120, digits: int = 3) -> Series:
    """a − (latest b observation dated on/before each a date).

    Used for real policy rates: policy rate minus the most recent inflation print,
    which works even when inflation is quarterly and the rate is monthly.
    """
    out, j = [], -1
    for d, v in a:
        while j + 1 < len(b) and b[j + 1][0] <= d:
            j += 1
        if j >= 0 and (date.fromisoformat(d) - date.fromisoformat(b[j][0])).days <= max_gap_days:
            out.append((d, round(v - b[j][1], digits)))
    return out


def yoy(series: Series, *, days: int = 365, tolerance: int = 10, digits: int = 2, smooth: int = 1) -> Series:
    """Percent change vs the observation ~1 year earlier (as-of, within `tolerance` days).

    `smooth` > 1 first replaces each value with the mean of the last `smooth` observations
    (e.g. 4 weekly points), which removes week-to-week noise in central bank balance sheets.
    """
    if smooth > 1:
        vals = [v for _, v in series]
        series = [(d, sum(vals[i - smooth + 1:i + 1]) / smooth) for i, (d, _) in enumerate(series) if i >= smooth - 1]
    out, j = [], 0
    dates = [date.fromisoformat(d) for d, _ in series]
    for i, (d, v) in enumerate(series):
        target = dates[i] - timedelta(days=days)
        while j + 1 < len(series) and dates[j + 1] <= target:
            j += 1
        if dates[j] <= target and (target - dates[j]).days <= tolerance and series[j][1]:
            out.append((d, round((v / series[j][1] - 1) * 100, digits)))
    return out


def year_end(series: Series) -> Series:
    """FRED annual projection series are dated YYYY-01-01 but refer to Q4 of YYYY."""
    return [(f"{d[:4]}-12-31", v) for d, v in series]


def to_ranges(series: Series) -> list[list[str]]:
    """Convert a 0/1 indicator series (e.g. NBER USREC) to [[start, end], ...]."""
    ranges, start, prev = [], None, None
    for d, v in series:
        if v >= 0.5 and start is None:
            start = d
        elif v < 0.5 and start is not None:
            ranges.append([start, prev])
            start = None
        prev = d
    if start is not None:
        ranges.append([start, prev])
    return ranges
