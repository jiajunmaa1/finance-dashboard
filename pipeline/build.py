"""Fetch every series in the catalog, validate it, and write one JSON bundle per page.

Resilience model: each series is fetched independently. If a fetch or validation
fails, the last good copy from the previous bundle is kept and flagged `stale`,
so one flaky source never blanks the dashboard.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from . import transforms
from .catalog import GROUPS, PAGES, PLAYBOOK, SERIES, START_DATE, source_info
from .http import FetchError, get, redact
from .sources import abs as abs_src
from .sources import fred, rba, yahoo

Series = list[tuple[str, float]]


class ValidationError(ValueError):
    pass


# Max expected age (days) of the latest observation, by frequency. Older = "overdue",
# which usually means a source discontinued or renamed a series.
MAX_AGE_DAYS = {"Daily": 10, "Daily (lagged)": 18, "Weekly": 21, "Monthly": 80, "Quarterly": 200, "Quarterly → monthly": 80}


def is_overdue(spec: dict, last_date: str | None, today: str) -> bool:
    limit = MAX_AGE_DAYS.get(spec["frequency"])
    if not limit or not last_date:
        return False
    age = (datetime.fromisoformat(today) - datetime.fromisoformat(last_date)).days
    return age > limit


# --------------------------------------------------------------------------- fetch
def fetch_raw(spec: dict) -> Series:
    src = spec["source"]
    if src == "fred":
        return fred.fetch(spec["id"], start=START_DATE, units=spec.get("units", "lin"))
    if src == "rba":
        return rba.fetch(spec["table"], spec["id"])
    if src == "abs":
        return abs_src.fetch(spec["flow"], spec["id"], start=START_DATE[:7])
    if src == "yahoo":
        try:
            values = yahoo.fetch(spec["id"], start=START_DATE)
            if values:
                return values
        except FetchError:
            if spec["id"] != "^AXVI":
                raise
        if spec["id"] == "^AXVI":
            from .sources import ft
            return ft.fetch()
        raise FetchError("Yahoo returned no closes")
    raise ValueError(f"unknown source {src}")


def compute_derived(spec: dict, inputs: list[Series]) -> Series:
    op, kw = spec["op"], spec.get("kwargs", {})
    if op == "stitch":
        return transforms.stitch(inputs[0], inputs[1])
    if op == "spread":
        return transforms.spread(inputs[0], inputs[1], **kw)
    if op == "asof_spread":
        return transforms.asof_spread(inputs[0], inputs[1], **kw)
    if op == "yoy":
        return transforms.yoy(inputs[0], **kw)
    raise ValueError(f"unknown derived op {op}")


def post_process(spec: dict, data: Series) -> Series:
    if spec.get("post") == "year_end":
        data = transforms.year_end(data)
    if spec.get("scale"):
        data = [(d, v * spec["scale"]) for d, v in data]
    data = [(d, round(v, 4)) for d, v in data if d >= START_DATE]
    return data


def validate(spec: dict, data: Series, previous: list | None) -> None:
    if not data:
        raise ValidationError("no observations returned")
    lo, hi = spec["bounds"]
    bad = [(d, v) for d, v in data if not (lo <= v <= hi)]
    if bad:
        raise ValidationError(f"{len(bad)} value(s) outside [{lo}, {hi}], e.g. {bad[-1]}")
    if previous and len(data) < 0.5 * len(previous):
        raise ValidationError(f"suspicious shrink: {len(data)} points vs {len(previous)} previously")


def resolve_source(key: str) -> dict:
    """Attribute derived series to the upstream sources they are computed from."""
    spec = SERIES[key]
    if spec["source"] != "derived":
        return source_info(spec)
    infos = [resolve_source(k) for k in spec["inputs"]]
    names = list(dict.fromkeys(i["name"].replace(" (computed)", "") for i in infos))
    return {"name": " + ".join(names) + " (computed)", "url": infos[0]["url"]}


# --------------------------------------------------------------------------- previous bundles
def load_previous(out_dir: Path, seed_url: str | None) -> tuple[dict, dict]:
    """Return ({series_key: series_entry}, {page: recessions}) from the last run."""
    series, recessions = {}, {}
    for page in PAGES:
        path = out_dir / f"{page}.json"
        bundle = None
        if path.exists():
            try:
                bundle = json.loads(path.read_text())
            except json.JSONDecodeError:
                bundle = None
        if bundle is None and seed_url:
            try:
                bundle = json.loads(get(f"{seed_url.rstrip('/')}/data/{page}.json", retries=2))
                print(f"  seeded previous {page} bundle from {seed_url}")
            except (FetchError, json.JSONDecodeError) as exc:
                print(f"  could not seed {page} bundle: {exc}")
        if bundle:
            series.update(bundle.get("series", {}))
            recessions[page] = bundle.get("recessions")
    return series, recessions


# --------------------------------------------------------------------------- orchestration
def chart_keys(chart: dict) -> set[str]:
    """Every series a chart references (lines, bands, reference lines, quadrant axes)."""
    keys = {s["key"] for s in chart.get("series", [])}
    keys.update(r["key"] for r in chart.get("refSeries", []))
    for band in chart.get("bands", []):
        keys.update((band["lower"], band["upper"]))
    for axis in ("x", "y"):
        if axis in chart:
            keys.add(chart[axis]["key"])
    return keys


def page_keys(page: dict) -> set[str]:
    keys = {t["key"] for t in page["tiles"]}
    for chart in page["charts"]:
        keys |= chart_keys(chart)
    return keys


def needed_keys() -> list[str]:
    keys: set[str] = set()
    for page in PAGES.values():
        keys |= page_keys(page)
        if page.get("recessions"):
            keys.add(page["recessions"])
    stack = list(keys)
    while stack:
        spec = SERIES[stack.pop()]
        for dep in spec.get("inputs", []):
            if dep not in keys:
                keys.add(dep)
                stack.append(dep)
    # raw sources first, derived afterwards (catalog order within each)
    ordered = [k for k in SERIES if k in keys]
    return [k for k in ordered if SERIES[k]["source"] != "derived"] + \
           [k for k in ordered if SERIES[k]["source"] == "derived"]


def run(out_dir: Path, *, seed_url: str | None = None, strict: bool = False) -> int:
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    out_dir.mkdir(parents=True, exist_ok=True)
    prev_series, prev_recessions = load_previous(out_dir, seed_url)
    results: dict[str, dict] = {}

    for key in needed_keys():
        spec = SERIES[key]
        prev = prev_series.get(key)
        try:
            if spec["source"] == "derived":
                inputs = [results[k] for k in spec["inputs"]]
                missing = [k for k, r in zip(spec["inputs"], inputs) if not r["data"]]
                if missing:
                    # Carry the root cause through so the page can say e.g. "needs a FRED API key".
                    causes = {results[k].get("error") or "" for k in missing}
                    hint = " (FRED_API_KEY is not set)" if any("FRED_API_KEY" in c for c in causes) else ""
                    raise FetchError(f"inputs unavailable: {', '.join(missing)}{hint}")
                data = compute_derived(spec, [[tuple(p) for p in r["data"]] for r in inputs])
                stale_inputs = [k for k, r in zip(spec["inputs"], inputs) if r["status"] != "ok"]
            else:
                data = fetch_raw(spec)
                stale_inputs = []
            data = post_process(spec, data)
            if key == "au_avix" and prev and prev.get("data") and data:
                if data[-1][0] < prev["data"][-1][0]:
                    raise FetchError("A-VIX source is behind the stored history")
                data = sorted({**dict(prev["data"]), **dict(data)}.items())
            validate(spec, data, prev.get("data") if prev else None)
            status = "stale" if stale_inputs else "ok"
            results[key] = {"data": [list(p) for p in data], "status": status,
                            "error": f"stale inputs: {', '.join(stale_inputs)}" if stale_inputs else None,
                            "last_success": prev.get("last_success") if stale_inputs and prev else now}
        except Exception as exc:  # noqa: BLE001 - any failure falls back to the last good copy
            message = redact(f"{type(exc).__name__}: {exc}")
            if prev and prev.get("data"):
                results[key] = {"data": prev["data"], "status": "stale", "error": message,
                                "last_success": prev.get("last_success")}
            else:
                results[key] = {"data": [], "status": "error", "error": message, "last_success": None}
        r = results[key]
        r["overdue"] = is_overdue(spec, r["data"][-1][0] if r["data"] else None, now[:10])
        flag = {"ok": "ok   ", "stale": "STALE", "error": "ERROR"}[r["status"]]
        last = r["data"][-1][0] if r["data"] else "-"
        lag = "  (OVERDUE: latest observation older than expected)" if r["overdue"] else ""
        print(f"  [{flag}] {key:<18} {len(r['data']):>6} pts  last={last}{lag}  {r['error'] or ''}")

    # ---- write bundles
    for page_id, page in PAGES.items():
        keys = page_keys(page)
        series_out = {}
        for key in sorted(keys):
            spec, r = SERIES[key], results[key]
            series_out[key] = {
                "label": spec["label"], "unit": spec["unit"], "frequency": spec["frequency"],
                "source": resolve_source(key), "status": r["status"], "error": r["error"],
                "last_success": r["last_success"], "overdue": r["overdue"],
                "last_date": r["data"][-1][0] if r["data"] else None,
                "data": r["data"],
            }
        recessions = None
        if page.get("recessions"):
            rec = results[page["recessions"]]
            recessions = transforms.to_ranges([tuple(p) for p in rec["data"]]) if rec["data"] \
                else prev_recessions.get(page_id)
        bundle = {
            "page": page_id, "title": page["title"], "generated_at": now, "groups": page.get("groups", GROUPS),
            "tiles": page["tiles"], "charts": page["charts"], "recessions": recessions,
            "playbook": PLAYBOOK, "series": series_out,
        }
        (out_dir / f"{page_id}.json").write_text(json.dumps(bundle, separators=(",", ":")))

    status = {
        "generated_at": now,
        "series": {k: {"status": r["status"], "error": r["error"], "points": len(r["data"]),
                       "overdue": r["overdue"],
                       "last_date": r["data"][-1][0] if r["data"] else None,
                       "last_success": r["last_success"]} for k, r in results.items()},
    }
    (out_dir / "status.json").write_text(json.dumps(status, indent=1))

    failed = {k: r for k, r in results.items() if r["status"] != "ok"}
    in_ci = os.environ.get("GITHUB_ACTIONS") == "true"
    if in_ci:
        for k, r in failed.items():
            print(f"::warning title=Series {k} {r['status']}::{r['error']}")
        for k, r in results.items():
            if r["overdue"]:
                print(f"::warning title=Series {k} overdue::latest observation {r['data'][-1][0]}")
    ok = len(results) - len(failed)
    print(f"\n{ok}/{len(results)} series refreshed; {len(failed)} stale/error. Output: {out_dir}")
    if all(r["status"] == "error" for r in results.values()):
        return 2
    return 1 if strict and failed else 0
