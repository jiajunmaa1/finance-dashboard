"""Offline unit tests for parsers, transforms and the fallback logic. Run: python -m unittest -v"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline import build, transforms
from pipeline.http import FetchError, redact
from pipeline.sources import abs as abs_src
from pipeline.sources import fred, ft, rba, yahoo

RBA_SAMPLE = """\ufeffF1 INTEREST RATES
Title,Cash Rate Target,3-month BABs/NCDs
Frequency,Daily,Daily
Units,Per cent,Per cent
Series ID,FIRMMCRTD,FIRMMBAB90D

04-Jan-2011,4.75,
31/01/2011,4.75,4.98
28-Feb-11,,5.01
not a date,1,2
"""

ABS_SAMPLE = """DATAFLOW,MEASURE,INDEX,TSEST,REGION,FREQ,TIME_PERIOD,OBS_VALUE
ABS:CPI(2.0.0),3,10001,10,50,M,2026-09,4.3
ABS:CPI(2.0.0),3,10001,10,50,M,2026-10,4.9
"""


class Avix(unittest.TestCase):
    def test_ft_close_and_mobile_date(self):
        row = ('<tr><td><span>Monday, December 21, 2026</span><span>Mon, Dec 21</span></td>'
               '<td>11.07</td><td>11.18</td><td>10.65</td><td>10.69</td><td>0</td></tr>')
        self.assertEqual(ft.parse(row), [("2026-12-21", 10.69)])

    def test_rate_limit(self):
        with mock.patch.object(yahoo, "fetch", side_effect=FetchError("429")), mock.patch.object(
                ft, "fetch", return_value=[("2026-12-21", 10.69)]):
            self.assertEqual(build.fetch_raw(build.SERIES["au_avix"]), [("2026-12-21", 10.69)])


class SourceParsers(unittest.TestCase):
    def test_rba_mixed_date_formats_and_blanks(self):
        t = rba.parse_table(RBA_SAMPLE)
        self.assertEqual(t["FIRMMCRTD"], [("2011-01-04", 4.75), ("2011-01-31", 4.75)])
        self.assertEqual(t["FIRMMBAB90D"], [("2011-01-31", 4.98), ("2011-02-28", 5.01)])

    def test_rba_missing_header_raises(self):
        with self.assertRaises(Exception):
            rba.parse_table("Title,foo\n01-Jan-2020,1\n")

    def test_abs_period_end_dates(self):
        self.assertEqual(abs_src.parse(ABS_SAMPLE), [("2026-09-30", 4.3), ("2026-10-31", 4.9)])
        self.assertEqual(abs_src.period_to_date("2026-Q3"), "2026-09-30")
        self.assertEqual(abs_src.period_to_date("2024-02"), "2024-02-29")

    def test_abs_no_records(self):
        with self.assertRaises(Exception):
            abs_src.parse("NoRecordsFound")

    def test_fred_skips_missing_dot(self):
        payload = {"observations": [{"date": "2026-01-02", "value": "4.3"}, {"date": "2026-01-01", "value": "."}]}
        self.assertEqual(fred.parse(payload), [("2026-01-02", 4.3)])

    def test_yahoo_parse(self):
        payload = {"chart": {"result": [{"timestamp": [1766008800, 1766095200],
                                         "indicators": {"quote": [{"close": [12.5, None]}]}}]}}
        out = yahoo.parse(payload, "Australia/Sydney")
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0][1], 12.5)

    def test_redact_hides_keys(self):
        self.assertNotIn("secret", redact("https://x?series_id=A&api_key=secret&file_type=json"))


class Transforms(unittest.TestCase):
    def test_stitch_prefers_recent(self):
        hist = [("2024-12-31", 2.4), ("2025-03-31", 2.4), ("2025-06-30", 2.1)]
        recent = [("2025-04-30", 2.4), ("2025-05-31", 2.1)]
        self.assertEqual(transforms.stitch(hist, recent), [("2024-12-31", 2.4), ("2025-03-31", 2.4)] + recent)

    def test_spread_by_month(self):
        a = [("2026-01-31", 5.0), ("2026-02-28", 5.2)]
        b = [("2026-01-30", 4.0), ("2026-03-31", 4.1)]
        self.assertEqual(transforms.spread(a, b, align="month"), [("2026-01-31", 1.0)])

    def test_asof_spread_uses_latest_prior_print(self):
        rate = [("2026-08-31", 4.85), ("2026-09-30", 4.85), ("2026-10-31", 4.85)]
        infl = [("2026-06-30", 3.0), ("2026-09-30", 3.5)]  # quarterly
        self.assertEqual(transforms.asof_spread(rate, infl),
                         [("2026-08-31", 1.85), ("2026-09-30", 1.35), ("2026-10-31", 1.35)])
        self.assertEqual(transforms.asof_spread(rate, [("2025-01-31", 3.0)]), [])  # too stale

    def test_yoy_with_smoothing(self):
        weekly = [(f"2025-{m:02d}-01", 100.0) for m in range(1, 13)] + [("2026-01-01", 110.0)]
        self.assertEqual(transforms.yoy(weekly, tolerance=31)[-1], ("2026-01-01", 10.0))
        smoothed = transforms.yoy([("2025-01-01", 100.0), ("2025-01-08", 100.0), ("2026-01-01", 120.0),
                                   ("2026-01-08", 100.0)], smooth=2)
        self.assertEqual(smoothed, [("2026-01-08", 10.0)])

    def test_year_end_and_ranges(self):
        self.assertEqual(transforms.year_end([("2027-01-01", 3.1)]), [("2027-12-31", 3.1)])
        rec = [("2020-01-01", 0), ("2020-03-01", 1), ("2020-04-01", 1), ("2020-05-01", 0)]
        self.assertEqual(transforms.to_ranges(rec), [["2020-03-01", "2020-04-01"]])


class BuildFallback(unittest.TestCase):
    def test_validate_bounds_and_shrink(self):
        spec = {"bounds": (0, 10)}
        with self.assertRaises(build.ValidationError):
            build.validate(spec, [("2026-01-01", 11.0)], None)
        with self.assertRaises(build.ValidationError):
            build.validate(spec, [("2026-01-01", 1.0)], [["d", 1]] * 10)
        build.validate(spec, [("2026-01-01", 1.0)], [["d", 1]])

    def test_failed_source_keeps_previous_data(self):
        """A source outage must not blank the dashboard: last good copy is kept as 'stale'."""
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            out = Path(tmp)
            good = [("2026-01-01", 4.0), ("2026-02-01", 4.1)]
            with mock.patch.object(build, "fetch_raw", return_value=good):
                build.run(out)
            first = json.loads((out / "us.json").read_text())
            self.assertEqual(first["series"]["us_unrate"]["status"], "ok")

            with mock.patch.object(build, "fetch_raw", side_effect=RuntimeError("boom")):
                code = build.run(out)
            second = json.loads((out / "us.json").read_text())
            s = second["series"]["us_unrate"]
            self.assertEqual(s["status"], "stale")
            self.assertEqual(s["data"], [list(p) for p in good])
            self.assertIn("boom", s["error"])
            self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
