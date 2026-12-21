"""Daily S&P/ASX 200 VIX closes from FT Markets (XVI:ASX)."""
from datetime import date, datetime
import json
import re

from ..http import FetchError, get


def parse(html):
    points = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        if len(cells) < 5:
            continue
        # The first cell contains both desktop and mobile versions of the date.
        stamp = re.search(r"<span[^>]*>([^<]+)</span>", cells[0])
        if not stamp or cells[4].strip() in ("", "--", "-"):
            continue
        day = datetime.strptime(stamp[1], "%A, %B %d, %Y").date()
        points[day.isoformat()] = float(cells[4])
    return sorted(points.items())


def fetch():
    today = date.today()
    history = {}
    # Annual windows keep each response within the endpoint's size limit.
    for year in range(today.year, today.year - 6, -1):
        end = min(today, date(year, 12, 31))
        url = ("https://markets.ft.com/data/equities/ajax/get-historical-prices"
               f"?startDate={year}/01/01&endDate={end:%Y/%m/%d}&symbol=26544407")
        try:
            history.update(parse(json.loads(get(url, retries=2))["html"]))
        except (FetchError, ValueError, KeyError):
            if not history:
                raise
            break
    if not history:
        raise FetchError("FT returned no XVI:ASX closes")
    return sorted(history.items())
