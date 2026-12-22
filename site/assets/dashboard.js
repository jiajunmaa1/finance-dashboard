// Generic dashboard renderer. Reads data/<page>.json (written by the Python
// pipeline) and builds filters, KPI tiles and charts from it. Nothing here is
// specific to a region: layout lives in pipeline/catalog.py.
(function () {
  "use strict";

  const PAGE = document.body.dataset.page;
  const STORE_KEY = "macro-filters-" + PAGE;
  const DAY = 864e5;
  const RANGES = [["1Y", 1], ["2Y", 2], ["5Y", 5], ["10Y", 10], ["Max", null]];
  // How far (days) a point may sit from the hovered date and still be shown in the tooltip.
  const TOLERANCE = { "Daily": 7, "Weekly": 4, "Monthly": 46, "Quarterly": 100, "Quarterly → monthly": 100, "Annual projection": 200 };
  const PATH_LINE = "path://M0,0L14,0L14,3L0,3Z";
  const PATH_DASH = "path://M0,0L5,0L5,3L0,3ZM9,0L14,0L14,3L9,3Z";

  let bundle = null;
  const instances = new Map(); // chart id -> echarts instance
  const legendState = new Map(); // chart id -> {series name: visible}, kept across re-renders
  const state = loadState();

  // ------------------------------------------------------------------ helpers
  function loadState() {
    const s = { range: "5Y", from: null, to: null, groups: null, recessions: true, thresholds: {} };
    try { Object.assign(s, JSON.parse(localStorage.getItem(STORE_KEY) || "{}")); } catch (e) { /* ignore */ }
    return s;
  }
  function saveState() { try { localStorage.setItem(STORE_KEY, JSON.stringify(state)); } catch (e) { /* ignore */ } }

  function el(tag, attrs, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v === true ? "" : v);
    }
    for (const kid of kids.flat()) if (kid != null) n.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    return n;
  }
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const cssVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const ts = (d) => Date.parse(d + "T00:00:00Z");
  const iso = (t) => new Date(t).toISOString().slice(0, 10);
  const S = (key) => bundle.series[key];

  function fmtDate(d, freq) {
    const dt = new Date(ts(d));
    const o = { timeZone: "UTC" };
    if (freq === "Monthly" || freq === "Quarterly → monthly") return dt.toLocaleDateString("en-AU", { ...o, month: "short", year: "numeric" });
    if (freq === "Quarterly") return "Q" + (Math.floor(dt.getUTCMonth() / 3) + 1) + " " + dt.getUTCFullYear();
    if (freq && freq.includes("rojection")) return "End-" + dt.getUTCFullYear() + " projection";
    return dt.toLocaleDateString("en-AU", { ...o, day: "numeric", month: "short", year: "numeric" });
  }
  function fmtVal(v, unit) {
    if (v == null || Number.isNaN(v)) return "–";
    if (typeof v === "string") return v;
    if (unit === "$tn") return "$" + v.toFixed(2) + "tn";
    if (unit === "$bn") return "$" + v.toFixed(0) + "bn";
    if (unit === "usd") return (v < 0 ? "−" : "") + "US$" + Math.abs(v).toLocaleString("en-US",
      Math.abs(v) >= 1000 ? { maximumFractionDigits: 0 } : { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    if (unit === "index") return v.toFixed(1);
    if (unit === "pp") return v.toFixed(2) + " pp";
    return v.toFixed(2) + "%";
  }
  function fmtAxis(v, unit) {
    const s = Math.abs(v) >= 10 || Number.isInteger(v) ? String(Math.round(v * 10) / 10) : v.toFixed(1);
    if (unit === "$tn" || unit === "$bn") return "$" + s + unit.slice(1);
    if (unit === "usd") return (v < 0 ? "−$" : "$") + Math.abs(v).toLocaleString("en-US", { maximumFractionDigits: 1 });
    return unit === "%" ? s + "%" : s;
  }
  function fmtDelta(d, unit) {
    if (Math.abs(d) < 1e-9) return "unchanged";
    const arrow = d > 0 ? "▲ " : "▼ ";
    if (unit === "$tn" || unit === "$bn" || unit === "usd") return arrow + fmtVal(Math.abs(d), unit);
    return unit === "index" ? arrow + Math.abs(d).toFixed(1) + " pts" : arrow + Math.abs(d).toFixed(2) + " pp";
  }
  function colors() {
    return {
      series: [1, 2, 3, 4].map((i) => cssVar("--series-" + i)),
      surface: cssVar("--surface"), text: cssVar("--text-primary"), text2: cssVar("--text-secondary"),
      grid: cssVar("--grid"), axis: cssVar("--axis"), border: cssVar("--border"),
      band: cssVar("--band"), refArea: cssVar("--ref-area"), recession: cssVar("--recession"),
    };
  }
  const hasData = (s) => s && s.data && s.data.length > 0;
  const isProjection = (s) => s && s.frequency && s.frequency.includes("rojection");

  // ------------------------------------------------------------------ time window
  function dataExtent() {
    let lo = Infinity, hi = -Infinity;
    for (const s of Object.values(bundle.series)) {
      if (!hasData(s) || isProjection(s)) continue;
      lo = Math.min(lo, ts(s.data[0][0])); hi = Math.max(hi, ts(s.data.at(-1)[0]));
    }
    if (!Number.isFinite(lo)) { hi = Date.now(); lo = hi - 5 * 365.25 * DAY; } // no data yet
    return [lo, hi];
  }
  function globalWindow() {
    const [lo, hi] = dataExtent();
    if (state.range === "custom") {
      return [state.from ? ts(state.from) : lo, state.to ? ts(state.to) : Infinity];
    }
    const yrs = (RANGES.find((r) => r[0] === state.range) || RANGES[2])[1];
    return [yrs ? hi - yrs * 365.25 * DAY : lo, Infinity];
  }
  function chartWindow(chart, win) {
    const keys = (chart.series || []).map((s) => s.key).concat((chart.bands || []).flatMap((b) => [b.lower, b.upper]));
    let lo = Infinity, hi = -Infinity;
    for (const k of keys) {
      const s = S(k);
      if (!hasData(s)) continue;
      lo = Math.min(lo, ts(s.data[0][0])); hi = Math.max(hi, ts(s.data.at(-1)[0]));
    }
    return [Math.max(win[0], lo), Math.min(win[1], hi + 15 * DAY)];
  }
  // Points inside [t0, t1] plus the one just before t0, so lines start at the left edge.
  function clip(data, t0, t1) {
    let start = 0;
    while (start < data.length && ts(data[start][0]) < t0) start++;
    const out = data.slice(Math.max(0, start - 1)).filter((p) => ts(p[0]) <= t1);
    return out;
  }

  // ------------------------------------------------------------------ filters
  function renderFilters() {
    const root = document.getElementById("filters");
    root.replaceChildren();
    const [lo, hi] = dataExtent();

    const seg = el("div", { class: "segmented", role: "group", "aria-label": "Date range" });
    for (const [label] of RANGES) {
      seg.append(el("button", {
        type: "button", "aria-pressed": String(state.range === label), text: label,
        onclick: () => { state.range = label; state.from = state.to = null; saveState(); renderFilters(); renderCharts(); },
      }));
    }
    const win = globalWindow();
    const from = el("input", { class: "date-input", type: "date", "aria-label": "From date", min: iso(lo), max: iso(hi), value: iso(Math.max(win[0], lo)) });
    const to = el("input", { class: "date-input", type: "date", "aria-label": "To date", min: iso(lo), value: iso(Math.min(win[1], hi)) });
    const onDate = () => {
      if (!from.value || !to.value || from.value > to.value) return;
      state.range = "custom"; state.from = from.value; state.to = to.value; saveState(); renderFilters(); renderCharts();
    };
    from.addEventListener("change", onDate); to.addEventListener("change", onDate);
    root.append(el("div", { class: "filter-group" }, el("span", { class: "filter-label", text: "Range" }), seg, from, el("span", { class: "filter-label", text: "to" }), to));

    const chips = el("div", { class: "filter-group", role: "group", "aria-label": "Indicator groups" }, el("span", { class: "filter-label", text: "Show" }));
    const active = state.groups;
    chips.append(el("button", { type: "button", class: "chip", "aria-pressed": String(!active), text: "All",
      onclick: () => { state.groups = null; saveState(); renderFilters(); applyGroups(); } }));
    for (const g of bundle.groups) {
      const on = !!active && active.includes(g.id);
      chips.append(el("button", { type: "button", class: "chip", "aria-pressed": String(on), text: g.label,
        onclick: () => {
          let next = active ? active.slice() : [];
          next = on ? next.filter((x) => x !== g.id) : next.concat(g.id);
          state.groups = next.length && next.length < bundle.groups.length ? next : null;
          saveState(); renderFilters(); applyGroups();
        } }));
    }
    root.append(chips);

    if (bundle.recessions && bundle.recessions.length) {
      const box = el("input", { type: "checkbox" });
      box.checked = !!state.recessions;
      box.addEventListener("change", () => { state.recessions = box.checked; saveState(); renderCharts(); });
      root.append(el("label", { class: "toggle" }, box, "Shade NBER recessions"));
    }
  }

  function applyGroups() {
    for (const chart of bundle.charts) {
      const card = document.getElementById("card-" + chart.id);
      const show = !state.groups || state.groups.includes(chart.group);
      card.hidden = !show;
      if (show) { const inst = instances.get(chart.id); if (inst) requestAnimationFrame(() => inst.resize()); }
    }
  }

  // ------------------------------------------------------------------ status helpers
  function statusBadges(keys) {
    const out = [];
    const stale = keys.filter((k) => S(k) && S(k).status === "stale");
    const failed = keys.filter((k) => S(k) && S(k).status === "error");
    const overdue = keys.filter((k) => S(k) && S(k).overdue);
    if (failed.length) out.push(el("span", { class: "badge err", title: failed.map((k) => S(k).label + ": " + S(k).error).join("\n"), text: "⚠ Unavailable" }));
    if (stale.length) out.push(el("span", { class: "badge warn", title: stale.map((k) => S(k).label + ": " + S(k).error).join("\n"), text: "⟳ Stale" }));
    if (overdue.length) out.push(el("span", { class: "badge warn", title: "Latest observation is older than usual for: " + overdue.map((k) => S(k).label).join(", "), text: "⏱ Source lagging" }));
    return out;
  }

  // ------------------------------------------------------------------ tiles
  function renderTiles() {
    const root = document.getElementById("tiles");
    root.replaceChildren();
    for (const tile of bundle.tiles) {
      const s = S(tile.key);
      const head = el("div", { class: "tile-head" },
        el("span", { class: "tile-label", text: tile.label, title: tile.label }),
        el("a", { class: "info", href: "definitions.html#" + tile.def, title: "How to read: " + tile.label, "aria-label": "Definition of " + tile.label, text: "?" }));
      // Hover/focus explainer. The tile is focusable so keyboard and touch users can open it too.
      const tipId = "tip-" + tile.key;
      const tip = tile.desc ? el("div", { class: "tile-tip", id: tipId, role: "tooltip" },
        el("strong", { text: tile.label }), el("p", { text: tile.desc })) : null;
      const tileAttrs = tile.desc ? { class: "tile has-tip", tabindex: "0", "aria-describedby": tipId } : { class: "tile" };
      if (!hasData(s)) {
        root.append(el("div", tileAttrs, head, el("div", { class: "tile-value", text: "–" }),
          el("div", { class: "tile-delta" }, ...statusBadges([tile.key])), tip));
        continue;
      }
      const data = s.data;
      const [lastD, lastV] = data.at(-1);
      let cmp = null, cmpLabel = "";
      if (tile.compare === "prev" && data.length > 1) {
        cmp = data.at(-2); cmpLabel = "vs " + fmtDate(cmp[0], s.frequency);
      } else {
        const days = tile.compare === "1y" ? 365 : 30;
        const target = ts(lastD) - days * DAY;
        for (let i = data.length - 1; i >= 0; i--) if (ts(data[i][0]) <= target) { cmp = data[i]; break; }
        cmpLabel = tile.compare === "1y" ? "vs 1Y ago" : "vs 1M ago";
      }
      const lowerIsBetter = ["unemployment", "vix", "credit-spreads", "bbb-spreads", "cpi", "core-inflation",
        "oil-volatility", "policy-uncertainty"].includes(tile.def);
      const change = cmp ? (lastV - cmp[1]) * (lowerIsBetter ? -1 : 1) : 0;
      // tone "neutral": prices and FX have no good/bad direction, so the delta is left uncoloured.
      const trend = tile.tone === "neutral" ? "" : change > 0 ? "positive" : change < 0 ? "negative" : "";
      const delta = cmp ? el("div", { class: "tile-delta" }, el("strong", { class: trend, text: fmtDelta(lastV - cmp[1], s.unit) }), " " + cmpLabel) : el("div", { class: "tile-delta", text: " " });
      const badges = statusBadges([tile.key]);
      root.append(el("div", tileAttrs, head,
        el("div", { class: "tile-value", text: fmtVal(lastV, s.unit) }),
        delta,
        el("div", { class: "tile-asof" }, "as of " + fmtDate(lastD, s.frequency) + " ", ...badges), tip));
    }
  }

  // ------------------------------------------------------------------ charts
  function chartKeys(chart) {
    if (chart.type === "quadrant") return [chart.x.key, chart.y.key];
    return chart.series.map((s) => s.key)
      .concat((chart.bands || []).flatMap((b) => [b.lower, b.upper]))
      .concat((chart.refSeries || []).map((r) => r.key));
  }

  function renderCards() {
    const root = document.getElementById("charts");
    root.replaceChildren();
    for (const chart of bundle.charts) {
      if (chart.type === "quadrant") { root.append(buildQuadrantCard(chart)); continue; }
      const keys = chartKeys(chart);
      const sources = new Map();
      for (const k of keys) if (S(k)) sources.set(S(k).source.name, S(k).source.url);
      const latest = keys.map(S).filter((s) => hasData(s) && !isProjection(s)).map((s) => s.data.at(-1)[0]).sort().at(-1);

      const chartDiv = el("div", { class: "chart", id: "chart-" + chart.id, role: "img", "aria-label": chart.title + " chart" });
      const tableWrap = el("div", { class: "table-wrap", hidden: true });
      const tableBtn = el("button", { type: "button", class: "link-btn", "aria-expanded": "false", text: "Table" });
      tableBtn.addEventListener("click", () => {
        const open = tableWrap.hidden;
        tableWrap.hidden = !open;
        tableBtn.setAttribute("aria-expanded", String(open));
        tableBtn.textContent = open ? "Hide table" : "Table";
        if (open) tableWrap.replaceChildren(buildTable(chart, 36));
      });
      const csvBtn = el("button", { type: "button", class: "link-btn", text: "CSV", onclick: () => downloadCsv(chart) });

      const notes = keys.map(S).filter((s) => s && s.status !== "ok" && hasData(s))
        .map((s) => s.label + ": showing last stored values (" + (s.error || "refresh failed") + ")");
      const missing = keys.map(S).filter((s) => s && !hasData(s));

      const sourceLinks = el("span", { class: "sources" }, "Source: ",
        ...Array.from(sources.entries()).flatMap(([name, url], i) => [i ? " · " : "", url ? el("a", { href: url, target: "_blank", rel: "noopener", text: name }) : name]));

      const guides = [
        ...(chart.refLines || []).map(r => r.label === "Inversion" ? "Inversion at 0" : r.label),
        ...(chart.refAreas || []).map(r => r.label),
        ...(chart.refSeries || []).filter(r => hasData(S(r.key))).map(r => {
          const sp = S(r.key);
          return r.label + " " + fmtVal(sp.data.at(-1)[1], sp.unit);
        }),
      ];
      const projections = chart.series.filter(r => r.style === "projection").map(r => S(r.key)).filter(hasData);
      const card = el("article", { class: "card", id: "card-" + chart.id, "aria-labelledby": "title-" + chart.id },
        el("div", { class: "card-head" },
          el("div", {},
            el("h2", { class: "card-title", id: "title-" + chart.id, text: chart.title }),
            el("p", { class: "card-sub", text: chart.subtitle })),
          el("a", { class: "info", href: "definitions.html#" + chart.def, "aria-label": "How to read " + chart.title, title: "How to read this chart", text: "?" })),
        chartDiv,
        guides.length ? el("div", { class: "chart-key" }, ...guides.map(label =>
          el("span", { class: chart.refAreas ? "area-key" : "line-key", text: label }))) : null,
        ...projections.map(sp => el("div", { class: "chart-key" },
          el("strong", { text: sp.label }),
          ...sp.data.map(([d, v]) => el("span", { text: d.slice(0, 4) + " · " + fmtVal(v, sp.unit) })))),

        notes.length ? el("p", { class: "notes", text: notes.join(" · ") }) : null,
        tableWrap,
        el("div", { class: "card-foot" },
          el("span", {}, sourceLinks, latest ? " · Latest " + fmtDate(latest) : "", " ", ...statusBadges(keys)),
          el("span", { class: "card-actions" }, tableBtn, csvBtn)));
      root.append(card);

      if (missing.length === chart.series.length) {
        const err = missing[0].error || "";
        const why = err.includes("FRED_API_KEY") ? "This chart needs a FRED API key (see the banner above)."
          : err ? "The source could not be reached on the last refresh; it will retry on the next run."
          : "Run the pipeline to fetch this series.";
        chartDiv.replaceWith(el("div", { class: "chart-empty", title: err }, "No data yet. " + why));
      }
    }
    applyGroups();
  }

  function buildOption(chart, win) {
    const C = colors();
    const [t0, t1] = chartWindow(chart, win);
    const series = [], meta = [], legend = [];
    let yMin = Infinity, yMax = -Infinity;
    const track = (v) => { if (v < yMin) yMin = v; if (v > yMax) yMax = v; };

    (chart.bands || []).forEach((b, i) => {
      const lo = S(b.lower), hi = S(b.upper);
      if (!hasData(lo) || !hasData(hi)) return;
      const hiMap = new Map(hi.data.map((p) => [p[0], p[1]]));
      const loData = [], diffData = [];
      for (const [d, v] of clip(lo.data, t0, t1)) {
        if (!hiMap.has(d)) continue;
        const up = hiMap.get(d);
        loData.push([ts(d), v]); diffData.push([ts(d), +(up - v).toFixed(4), up]);
      }
      const common = { type: "line", stack: "band" + i, step: "end", symbol: "none", lineStyle: { opacity: 0 }, emphasis: { disabled: true }, z: 1 };
      series.push({ ...common, name: "__band_lo_" + i, data: loData, silent: true });
      meta.push({ kind: "bandLo" });
      series.push({ ...common, name: b.label, data: diffData, areaStyle: { color: C.band, opacity: 1 } });
      meta.push({ kind: "band", label: b.label, unit: chart.unit, freq: lo.frequency, color: C.band, data: diffData });
      legend.push({ name: b.label, icon: "rect", itemStyle: { color: C.band } });
    });

    for (const s of chart.series) {
      const spec = S(s.key);
      if (!hasData(spec)) continue;
      const color = C.series[(s.slot || 1) - 1];
      const proj = s.style === "projection";
      const data = clip(spec.data, t0, t1).map(([d, v]) => [ts(d), v]);
      data.forEach((p) => { if (p[0] >= t0) track(p[1]); });
      series.push({
        type: "line", name: spec.label, data, z: proj ? 4 : 3,
        step: s.style === "step" ? "end" : false,
        showSymbol: proj, showAllSymbol: proj, symbol: proj ? "circle" : "none", symbolSize: 9,
        itemStyle: { color, borderColor: C.surface, borderWidth: 2 },
        lineStyle: { width: 2, color, type: proj ? "dashed" : "solid" },
        sampling: !proj && s.style !== "step" && data.length > 1200 ? "lttb" : undefined,
        emphasis: { disabled: true },
      });
      meta.push({ kind: "line", label: spec.label, unit: spec.unit, freq: spec.frequency, color, dash: proj, data });
      legend.push({ name: spec.label, icon: proj ? PATH_DASH : PATH_LINE, itemStyle: { color } });
    }
    const firstLine = meta.findIndex((m) => m.kind === "line");
    if (firstLine === -1) return null;

    // reference lines / areas / recessions
    const lines = (chart.refLines || []).map((r) => ({ yAxis: r.y, name: r.label }));
    for (const r of chart.refSeries || []) {
      const sp = S(r.key);
      if (hasData(sp)) { const v = sp.data.at(-1)[1]; lines.push({ yAxis: v, name: r.label + ": " + fmtVal(v, sp.unit) }); }
    }
    const areas = (chart.refAreas || []).map((a) => [{ yAxis: a.from, name: a.label, itemStyle: { color: C.refArea } }, { yAxis: a.to }]);
    if (PAGE && bundle.recessions && state.recessions) {
      for (const [s, e] of bundle.recessions) {
        const a = ts(s), b = ts(e) + 30 * DAY;
        if (b < t0 || a > t1) continue;
        areas.push([{ xAxis: Math.max(a, t0), itemStyle: { color: C.recession }, label: { show: false } }, { xAxis: Math.min(b, t1) }]);
      }
    }
    lines.forEach((l) => track(l.yAxis));
    (chart.refAreas || []).forEach((a) => { track(a.from); track(a.to); });
    series[firstLine].markLine = {
      silent: true, symbol: "none", animation: false,
      lineStyle: { color: C.text2, type: [4, 4], width: 1, opacity: 0.8 },
      label: { show: false },
      data: lines,
    };
    series[firstLine].markArea = {
      silent: true, animation: false,
      label: { show: false },
      data: areas,
    };
    // invisible series that stretches the y-axis to include thresholds while keeping nice ticks
    if (Number.isFinite(yMin)) {
      series.push({ type: "scatter", name: "__extent", data: [[t0, yMin], [t0, yMax]], symbolSize: 0, silent: true, tooltip: { show: false } });
      meta.push({ kind: "ghost" });
    }

    const showLegend = legend.length > 1;
    return {
      animationDuration: 300,
      aria: { enabled: true },
      textStyle: { fontFamily: getComputedStyle(document.body).fontFamily },
      grid: { left: 4, right: 12, top: showLegend ? 36 : 12, bottom: 4, containLabel: true },
      legend: showLegend ? {
        data: legend, selected: legendState.get(chart.id) || {}, top: 0, left: 0, type: "scroll", itemWidth: 14, itemHeight: 3, itemGap: 16,
        textStyle: { color: C.text2, fontSize: 12 }, inactiveColor: C.axis,
        pageTextStyle: { color: C.text2 }, pageIconColor: C.text2,
      } : { show: false },
      tooltip: {
        trigger: "axis", confine: true, padding: [8, 10], backgroundColor: C.surface, borderColor: C.border, borderWidth: 1,
        textStyle: { color: C.text }, extraCssText: "box-shadow:0 4px 16px rgba(0,0,0,.12);border-radius:8px;",
        axisPointer: { type: "line", snap: false, lineStyle: { color: C.text2, width: 1, opacity: 0.6 }, label: { show: false } },
        formatter: (params) => tooltipHtml(params, meta, legendState.get(chart.id) || {}),
      },
      xAxis: {
        type: "time", min: t0, max: t1,
        axisLine: { lineStyle: { color: C.axis } }, axisTick: { show: false },
        axisLabel: { color: C.text2, fontSize: 11, hideOverlap: true }, splitLine: { show: false },
      },
      yAxis: {
        type: "value", scale: true, splitNumber: 4,
        axisLabel: { color: C.text2, fontSize: 11, formatter: (v) => fmtAxis(v, chart.unit) },
        splitLine: { lineStyle: { color: C.grid, width: 1 } }, axisLine: { show: false },
      },
      series,
    };
  }

  // Nearest point to t in a date-sorted [[t, v, ...], ...] array (binary search).
  function nearest(data, t) {
    let lo = 0, hi = data.length - 1;
    if (hi < 0) return null;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (data[mid][0] <= t) lo = mid; else hi = mid; }
    return Math.abs(data[lo][0] - t) <= Math.abs(data[hi][0] - t) ? data[lo] : data[hi];
  }

  // ECharts' axis tooltip only reports series tied for the closest x, which drops
  // series whose dates differ slightly (e.g. bank holidays). Look each one up ourselves.
  function tooltipHtml(params, meta, selected) {
    if (!params || !params.length) return "";
    const hover = params[0].axisValue;
    let rows = "";
    for (const m of meta) {
      if (!m || m.kind === "bandLo" || m.kind === "ghost" || selected[m.label] === false) continue;
      const pt = nearest(m.data, hover);
      if (!pt) continue;
      const [t, v, upper] = pt;
      const tol = (TOLERANCE[m.freq] != null ? TOLERANCE[m.freq] : 46) * DAY;
      if (Math.abs(t - hover) > tol) continue;
      let val, key;
      if (m.kind === "band") {
        val = (upper - v).toFixed(2) + "–" + fmtVal(upper, m.unit);
        key = '<span class="tt-key band" style="background:' + esc(m.color) + '"></span>';
      } else {
        val = fmtVal(v, m.unit);
        key = '<span class="tt-key' + (m.dash ? " dash" : "") + '" style="border-color:' + esc(m.color) + '"></span>';
      }
      const when = Math.abs(t - hover) > 1.5 * DAY ? ' <span class="tt-when">' + esc(fmtDate(iso(t), m.freq)) + "</span>" : "";
      rows += '<div class="tt-row">' + key + '<span class="tt-val">' + esc(val) + '</span><span class="tt-name">' + esc(m.label) + when + "</span></div>";
    }
    return '<div class="tt"><div class="tt-date">' + esc(fmtDate(iso(hover))) + "</div>" +
      (rows || '<div class="tt-name">No observation near this date</div>') + "</div>";
  }

  function ensureInstance(id, div) {
    let inst = instances.get(id);
    if (!inst) {
      inst = echarts.init(div, null, { renderer: "canvas" });
      instances.set(id, inst);
      window.macroCharts = instances; // handy for debugging in the console
      new ResizeObserver(() => { if (!inst.isDisposed()) inst.resize(); }).observe(div);
      inst.on("legendselectchanged", (e) => legendState.set(id, e.selected));
    }
    return inst;
  }

  function renderCharts() {
    const win = globalWindow();
    for (const chart of bundle.charts) {
      if (chart.type === "quadrant") { renderQuadrant(chart, win); continue; }
      const div = document.getElementById("chart-" + chart.id);
      if (!div) continue;
      const inst = ensureInstance(chart.id, div);
      const option = buildOption(chart, win);
      if (option) inst.setOption(option, { notMerge: true });
    }
  }

  function resetCharts() {
    for (const inst of instances.values()) inst.dispose();
    instances.clear();
    renderCharts();
  }

  // ------------------------------------------------------------------ liquidity quadrant
  const Q_ORDER = ["expanding_low", "expanding_high", "contracting_low", "contracting_high"];
  const fmtMonth = (m) => new Date(ts(m + "-01")).toLocaleDateString("en-AU", { timeZone: "UTC", month: "short", year: "numeric" });
  const signed = (v) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(1);
  const swatch = (color) => el("span", { class: "swatch", style: "background:" + color });

  function thresholdFor(chart) {
    const t = (state.thresholds || {})[chart.id];
    return t != null ? t : chart.x.threshold;
  }
  function regimeOf(p, chart, thr) {
    return (p.y >= chart.y.threshold ? "expanding" : "contracting") + "_" + (p.x >= thr ? "high" : "low");
  }
  // One point per month: last reading of each input in that month, joined on YYYY-MM.
  function quadrantPoints(chart) {
    const xs = S(chart.x.key), ys = S(chart.y.key);
    if (!hasData(xs) || !hasData(ys)) return [];
    const lastPerMonth = (s) => { const m = new Map(); for (const [d, v] of s.data) m.set(d.slice(0, 7), v); return m; };
    const xm = lastPerMonth(xs), ym = lastPerMonth(ys);
    return Array.from(xm.keys()).sort().filter((k) => ym.has(k))
      .map((k) => ({ m: k, t: ts(k + "-01"), x: xm.get(k), y: ym.get(k) }));
  }
  function niceStep(span) {
    const rough = span / 5, pow = Math.pow(10, Math.floor(Math.log10(rough))), n = rough / pow;
    return (n < 1.5 ? 1 : n < 3 ? 2 : n < 7 ? 5 : 10) * pow;
  }
  function niceRange(values) {
    let lo = Math.min(...values), hi = Math.max(...values);
    const span = Math.max(hi - lo, 1);
    lo -= span * 0.08; hi += span * 0.08;
    const step = niceStep(hi - lo);
    return [Math.floor(lo / step) * step, Math.ceil(hi / step) * step, step];
  }

  function buildQuadrantCard(chart) {
    const keys = chartKeys(chart);
    const sources = new Map();
    for (const k of keys) if (S(k)) sources.set(S(k).source.name, S(k).source.url);
    const thrSel = el("select", { class: "date-input", "aria-label": "Real rate counted as high at or above" });
    for (const t of bundle.playbook.thresholds) {
      const o = el("option", { value: String(t), text: t.toFixed(1) + "%" });
      if (t === thresholdFor(chart)) o.selected = true;
      thrSel.append(o);
    }
    thrSel.addEventListener("change", () => {
      state.thresholds = Object.assign({}, state.thresholds, { [chart.id]: parseFloat(thrSel.value) });
      saveState(); renderQuadrant(chart, globalWindow());
    });
    const tableWrap = el("div", { class: "table-wrap", hidden: true });
    const tableBtn = el("button", { type: "button", class: "link-btn", "aria-expanded": "false", text: "Table" });
    tableBtn.addEventListener("click", () => {
      const open = tableWrap.hidden;
      tableWrap.hidden = !open; tableBtn.setAttribute("aria-expanded", String(open));
      tableBtn.textContent = open ? "Hide table" : "Table";
      if (open) tableWrap.replaceChildren(buildTable(chart, 36));
    });
    const csvBtn = el("button", { type: "button", class: "link-btn", text: "CSV", onclick: () => downloadCsv(chart) });
    const sourceLinks = el("span", { class: "sources" }, "Source: ",
      ...Array.from(sources.entries()).flatMap(([name, url], i) => [i ? " · " : "", url ? el("a", { href: url, target: "_blank", rel: "noopener", text: name }) : name]));
    const notes = keys.map(S).filter((s) => s && s.status !== "ok" && hasData(s))
      .map((s) => s.label + ": showing last stored values (" + (s.error || "refresh failed") + ")");

    const body = quadrantPoints(chart).length
      ? el("div", { class: "quad-grid" },
          el("div", { class: "quad-main" },
            el("div", { class: "chart quad", id: "chart-" + chart.id, role: "img", "aria-label": chart.title + " quadrant chart" }),
            el("p", { class: "strip-label", text: "Regime timeline" }),
            el("div", { class: "strip", id: "strip-" + chart.id, role: "img", "aria-label": "Regime by month" })),
          el("div", { class: "playbook", id: "playbook-" + chart.id }))
      : el("div", { class: "chart-empty" }, "No data yet. " +
          (Object.values(bundle.series).some((s) => s.error && s.error.includes("FRED_API_KEY"))
            ? "This chart needs a FRED API key (see the banner above)."
            : "Its inputs could not be fetched on the last refresh."));

    return el("article", { class: "card wide", id: "card-" + chart.id, "aria-labelledby": "title-" + chart.id },
      el("div", { class: "card-head" },
        el("div", {},
          el("h2", { class: "card-title", id: "title-" + chart.id, text: chart.title }),
          el("p", { class: "card-sub", text: chart.subtitle })),
        el("a", { class: "info", href: "definitions.html#" + chart.def, "aria-label": "How to read " + chart.title, title: "How to read this chart", text: "?" })),
      el("div", { class: "regime-bar", hidden: !quadrantPoints(chart).length },
        el("div", { class: "regime-now", id: "regime-now-" + chart.id }),
        el("label", { class: "toggle" }, "Real rate counts as high at ≥", thrSel)),
      body,
      notes.length ? el("p", { class: "notes", text: notes.join(" · ") }) : null,
      tableWrap,
      el("div", { class: "card-foot" },
        el("span", {}, sourceLinks, " ", ...statusBadges(keys)),
        el("span", { class: "card-actions" }, tableBtn, csvBtn)));
  }

  let selectedMonth = null;
  const monthLabel = fmtMonth; // "Nov 2026"

  function renderQuadrant(chart, win) {
    const all = quadrantPoints(chart);
    const div = document.getElementById("chart-" + chart.id);
    if (!all.length || !div) return;
    const thr = thresholdFor(chart);
    let pts = all.filter((p) => p.t >= win[0] - 31 * DAY && p.t <= win[1]);
    if (!pts.length) pts = all.slice(-1);
    pts.forEach((p) => { p.q = regimeOf(p, chart, thr); });
    const point = pts.find(p => p.m === selectedMonth) || pts.at(-1);
    if (point === pts.at(-1)) selectedMonth = null;
    ensureInstance(chart.id, div).setOption(quadrantOption(chart, pts, thr, div.clientWidth < 560, point), { notMerge: true });
    const strip = ensureInstance(chart.id + "-strip", document.getElementById("strip-" + chart.id));
    strip.setOption(stripOption(pts, point), { notMerge: true });
    strip.off("click");
    strip.on("click", event => {
      if (!event.data?.p) return;
      selectedMonth = event.data.p.m;
      renderQuadrant(chart, win);
    });
    renderPlaybook(chart, pts, point);
  }

  function quadrantOption(chart, pts, thr, compact, last) {
    const C = colors(), Q = bundle.playbook.quadrants, yT = chart.y.threshold;
    const col = (k) => C.series[Q[k].slot - 1];
    const [x0, x1, xs] = niceRange(pts.map((p) => p.x).concat(thr));
    const [y0, y1, ys] = niceRange(pts.map((p) => p.y).concat(yT));
    const n = pts.length;
    const byQ = Object.fromEntries(Q_ORDER.map((k) => [k, []]));
    pts.forEach((p, i) => byQ[p.q].push({ value: [p.x, p.y], p, itemStyle: { opacity: n > 1 ? 0.2 + 0.8 * i / (n - 1) : 1 } }));
    const area = (k, a, b, pos) => [
      { name: compact ? (Q[k].short || Q[k].name) : Q[k].name, xAxis: a[0], yAxis: a[1], itemStyle: { color: col(k), opacity: 0.08 }, label: { position: pos } },
      { xAxis: b[0], yAxis: b[1] }];
    const axisCommon = {
      type: "value", nameLocation: "middle", nameTextStyle: { color: C.text2, fontSize: 12 },
      axisLabel: { color: C.text2, fontSize: 11, formatter: (v) => fmtAxis(v, "%") },
      splitLine: { lineStyle: { color: C.grid } }, axisLine: { show: false }, axisTick: { show: false },
    };
    return {
      animationDuration: 300,
      textStyle: { fontFamily: getComputedStyle(document.body).fontFamily },
      grid: { left: 36, right: 24, top: 28, bottom: 36, containLabel: true },
      tooltip: {
        trigger: "item", confine: true, padding: [8, 10], backgroundColor: C.surface, borderColor: C.border, borderWidth: 1,
        textStyle: { color: C.text }, extraCssText: "box-shadow:0 4px 16px rgba(0,0,0,.12);border-radius:8px;",
        formatter: (p) => {
          const d = p.data && p.data.p;
          if (!d) return "";
          return '<div class="tt"><div class="tt-date">' + esc(fmtMonth(d.m)) + "</div>" +
            '<div class="tt-row"><span class="tt-key band" style="background:' + esc(col(d.q)) + '"></span><span class="tt-val">' + esc(Q[d.q].name) + "</span><span></span></div>" +
            '<div class="tt-row"><span></span><span class="tt-val">' + esc(fmtVal(d.x, "%")) + '</span><span class="tt-name">Real policy rate</span></div>' +
            '<div class="tt-row"><span></span><span class="tt-val">' + esc(signed(d.y) + "%") + '</span><span class="tt-name">Balance sheet, YoY</span></div></div>';
        },
      },
      xAxis: { ...axisCommon, min: x0, max: x1, interval: xs, name: chart.x.label, nameGap: 28 },
      yAxis: { ...axisCommon, min: y0, max: y1, interval: ys, name: chart.y.label, nameGap: 44 },
      series: [
        {
          type: "line", data: pts.map((p) => [p.x, p.y]), symbol: "none", silent: true, z: 1,
          lineStyle: { color: C.axis, width: 1 }, tooltip: { show: false },
          markArea: {
            silent: true, label: { color: C.text2, fontSize: 11, fontWeight: 600 },
            data: [area("expanding_low", [x0, yT], [thr, y1], "insideTopLeft"),
                   area("expanding_high", [thr, yT], [x1, y1], "insideTopRight"),
                   area("contracting_low", [x0, y0], [thr, yT], "insideBottomLeft"),
                   area("contracting_high", [thr, y0], [x1, yT], "insideBottomRight")],
          },
          markLine: {
            silent: true, symbol: "none", lineStyle: { color: C.text2, width: 1, type: "solid", opacity: 0.6 },
            label: { color: C.text2, fontSize: 11 },
            data: [{ xAxis: thr, label: { formatter: "high ≥ " + thr.toFixed(1) + "%", position: "end" } },
                   { yAxis: yT, label: { formatter: "↑ expanding · contracting ↓", position: "insideStartTop" } }],
          },
        },
        ...Q_ORDER.map((k) => ({
          type: "scatter", name: Q[k].name, data: byQ[k], symbolSize: 8, z: 3,
          itemStyle: { color: col(k), borderColor: C.surface, borderWidth: 1 },
          emphasis: { scale: 1.6 },
        })),
        {
          type: "scatter", name: "Selected month", z: 5, symbolSize: 16,
          data: [{ value: [last.x, last.y], p: last }],
          itemStyle: { color: col(last.q), borderColor: C.text, borderWidth: 2 },
          label: { show: true, formatter: monthLabel(last.m), position: "top", distance: 8, color: C.text, fontSize: 12, fontWeight: 600 },
        },
      ],
    };
  }

  function stripOption(pts, point) {
    const C = colors(), Q = bundle.playbook.quadrants;
    const data = pts.map((p) => {
      const [y, m] = p.m.split("-").map(Number);
      return { value: [p.t, Date.UTC(y, m, 1), 0], p };
    });
    return {
      animation: false,
      grid: { left: 36, right: 24, top: 2, bottom: 22 },
      xAxis: { type: "time", min: data[0].value[0], max: data.at(-1).value[1],
               axisLabel: { color: C.text2, fontSize: 11, hideOverlap: true }, axisLine: { lineStyle: { color: C.axis } },
               axisTick: { show: false }, splitLine: { show: false } },
      yAxis: { type: "category", data: ["regime"], show: false },
      tooltip: {
        trigger: "item", confine: true, padding: [6, 10], backgroundColor: C.surface, borderColor: C.border, borderWidth: 1,
        textStyle: { color: C.text, fontSize: 12 },
        formatter: (p) => esc(fmtMonth(p.data.p.m)) + " · <b>" + esc(Q[p.data.p.q].name) + "</b>",
      },
      series: [{
        type: "custom", data, encode: { x: [0, 1], y: 2 },
        renderItem: (params, api) => {
          const s = api.coord([api.value(0), 0]), e = api.coord([api.value(1), 0]);
          const h = api.size([0, 1])[1] * 0.8;
          const p = data[params.dataIndex].p;
          return { type: "rect", shape: { x: s[0], y: s[1] - h / 2, width: Math.max(1, e[0] - s[0]), height: h },
                   style: { fill: C.series[Q[p.q].slot - 1], stroke: p === point ? C.text : null, lineWidth: 2 } };
        },
      }],
    };
  }

  function renderPlaybook(chart, pts, point) {
    const C = colors(), Q = bundle.playbook.quadrants;
    const counts = {};
    pts.forEach(p => { counts[p.q] = (counts[p.q] || 0) + 1; });
    // Newest first, grouped by year so a long history stays scannable.
    const byYear = new Map();
    for (const p of pts.slice().reverse()) {
      const y = p.m.slice(0, 4);
      if (!byYear.has(y)) byYear.set(y, []);
      byYear.get(y).push(el("option", { value: p.m, selected: p === point,
        text: monthLabel(p.m) + (p === pts.at(-1) ? " (latest)" : "") }));
    }
    const picker = el("select", { class: "date-input month-select", id: "month-" + chart.id, onchange: event => {
      selectedMonth = event.target.value;
      renderQuadrant(chart, globalWindow());
      document.getElementById("month-" + chart.id).focus();
    } }, ...Array.from(byYear, ([y, opts]) => el("optgroup", { label: y }, ...opts)));
    const latestBtn = point === pts.at(-1) ? null : el("button", { type: "button", class: "link-btn", text: "Back to latest",
      onclick: () => { selectedMonth = null; renderQuadrant(chart, globalWindow()); } });
    document.getElementById("regime-now-" + chart.id).replaceChildren(
      el("label", { class: "regime-label", for: "month-" + chart.id, text: "Month" }), picker,
      el("span", { class: "regime-name" }, swatch(C.series[Q[point.q].slot - 1]), Q[point.q].name),
      ...(latestBtn ? [latestBtn] : []));
    document.getElementById("playbook-" + chart.id).replaceChildren(
      el("table", {},
        el("thead", {}, el("tr", {}, ...["Regime", "Share of months"].map(h => el("th", { scope: "col", text: h })))),
        el("tbody", {}, ...Q_ORDER.map(k => el("tr", { class: k === point.q ? "is-now" : null },
          el("td", {}, swatch(C.series[Q[k].slot - 1]), " ", Q[k].name, el("div", { class: "fine", text: Q[k].when })),
          el("td", { text: Math.round(100 * (counts[k] || 0) / pts.length) + "%" }))))),
      el("div", { class: "chart-key", "aria-live": "polite" },
        el("strong", { text: monthLabel(point.m) }),
        el("span", { text: "Real policy rate " + point.x.toFixed(2) + "%" }),
        el("span", { text: "Fed balance sheet YoY " + point.y.toFixed(2) + "%" })));
  }

  // ------------------------------------------------------------------ table + CSV
  function mergedRows(chart) {
    if (chart.type === "quadrant") {
      const thr = thresholdFor(chart), Q = bundle.playbook.quadrants;
      const cols = [{ label: S(chart.x.key).label, s: { unit: "%" } }, { label: S(chart.y.key).label, s: { unit: "%" } },
        { label: "Regime (high real rate ≥ " + thr.toFixed(1) + "%)", s: { unit: "text" } }];
      return { cols, rows: quadrantPoints(chart).map((p) => [p.m, p.x, p.y, Q[regimeOf(p, chart, thr)].name]) };
    }
    const cols = [];
    for (const b of chart.bands || []) {
      if (hasData(S(b.lower))) cols.push({ label: S(b.lower).label, s: S(b.lower) });
      if (hasData(S(b.upper))) cols.push({ label: S(b.upper).label, s: S(b.upper) });
    }
    for (const x of chart.series) if (hasData(S(x.key))) cols.push({ label: S(x.key).label, s: S(x.key) });
    const byDate = new Map();
    cols.forEach((c, i) => {
      for (const [d, v] of c.s.data) {
        if (!byDate.has(d)) byDate.set(d, new Array(cols.length).fill(null));
        byDate.get(d)[i] = v;
      }
    });
    const dates = Array.from(byDate.keys()).sort();
    return { cols, rows: dates.map((d) => [d, ...byDate.get(d)]) };
  }

  function buildTable(chart, limit) {
    const { cols, rows } = mergedRows(chart);
    const recent = rows.slice(-limit).reverse();
    const table = el("table", { class: "data" },
      el("caption", { class: "visually-hidden", text: chart.title + ": latest " + recent.length + " observations" }),
      el("thead", {}, el("tr", {}, el("th", { scope: "col", text: "Date" }), ...cols.map((c) => el("th", { scope: "col", text: c.label })))),
      el("tbody", {}, ...recent.map((r) => el("tr", {}, el("td", { text: r[0] }),
        ...r.slice(1).map((v, i) => el("td", { text: v == null ? "" : fmtVal(v, cols[i].s.unit) }))))));
    return table;
  }

  function downloadCsv(chart) {
    const { cols, rows } = mergedRows(chart);
    const q = (s) => '"' + String(s).replace(/"/g, '""') + '"';
    const lines = [["date", ...cols.map((c) => c.label)].map(q).join(",")]
      .concat(rows.map((r) => r.map((v) => (v == null ? "" : v)).join(",")));
    const blob = new Blob([lines.join("\n")], { type: "text/csv" });
    const a = el("a", { href: URL.createObjectURL(blob), download: chart.id + ".csv" });
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  // ------------------------------------------------------------------ header + boot
  function renderHeader() {
    const when = new Date(bundle.generated_at);
    const meta = document.getElementById("refreshed");
    meta.textContent = "Data refreshed " + when.toLocaleString("en-AU", { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" });
    const all = Object.values(bundle.series);
    const bad = all.filter((s) => s.status !== "ok").length;
    const health = document.getElementById("health");
    health.replaceChildren(bad
      ? el("span", { class: "badge warn", title: all.filter((s) => s.status !== "ok").map((s) => s.label + ": " + s.error).join("\n"), text: "⚠ " + bad + " of " + all.length + " series stale or unavailable" })
      : el("span", { class: "badge ok", text: "✓ All " + all.length + " series up to date" }));

    const banner = document.getElementById("banner");
    const keyMissing = all.some((s) => s.error && s.error.includes("FRED_API_KEY"));
    if (keyMissing) {
      banner.hidden = false;
      banner.replaceChildren("Some series need a free FRED API key. Get one at ",
        el("a", { href: "https://fred.stlouisfed.org/docs/api/api_key.html", target: "_blank", rel: "noopener", text: "fred.stlouisfed.org" }),
        ", then put ", el("code", { text: "FRED_API_KEY=…" }), " in a ", el("code", { text: ".env" }),
        " file (or the GitHub Actions secret) and re-run ", el("code", { text: "python -m pipeline" }), ".");
    }
  }

  function showLoadError(err) {
    document.body.classList.remove("loading");
    const banner = document.getElementById("banner");
    banner.hidden = false;
    banner.className = "banner err";
    banner.replaceChildren(
      "Couldn't load ", el("code", { text: "data/" + PAGE + ".json" }), " (" + err.message + "). ",
      "Build the data with ", el("code", { text: "python -m pipeline" }),
      " and serve the site over HTTP, e.g. ", el("code", { text: "python3 -m http.server -d site 8000" }),
      " (opening the HTML file directly won't work).");
  }

  async function boot() {
    try {
      const res = await fetch("data/" + PAGE + ".json", { cache: "no-cache" });
      if (!res.ok) throw new Error("HTTP " + res.status);
      bundle = await res.json();
    } catch (err) {
      showLoadError(err);
      return;
    }
    renderHeader();
    renderFilters();
    renderTiles();
    renderCards();
    renderCharts();
    document.body.classList.remove("loading");
    document.addEventListener("themechange", () => requestAnimationFrame(resetCharts));
  }

  if (typeof echarts === "undefined") {
    showLoadError(new Error("chart library failed to load – check your connection"));
  } else {
    boot();
  }
})();
