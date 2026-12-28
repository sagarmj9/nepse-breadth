/* A chart of one or more panels on the same dates, with the same controls as the Breadth charts:
   mouse wheel or pinch zooms, drag moves, − / + and Full screen buttons, double click on the prices resets them.
   const c = ZoomChart(host, {ranges: {"1Y": 12, All: 0}, range: "All"});     months to show, 0 = everything
   c.set([{title, h: height, lines: [{type: "line|area|base|bars", data: [[day, value]], color: "--blue", name, fmt, axis, dash, width, dots}]}])
   colour names that start with -- are the site's colours and follow the theme. */
(function () {
  "use strict";
  const root = document.documentElement;
  const css = (v) => (v.startsWith("--") ? getComputedStyle(root).getPropertyValue(v).trim() : v);
  const alpha = (hex, a) => { const n = parseInt(hex.slice(1), 16); return "rgba(" + (n >> 16) + "," + ((n >> 8) & 255) + "," + (n & 255) + "," + a + ")"; };
  const MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
  const day = (d) => +d.slice(8, 10) + " " + MON[+d.slice(5, 7) - 1] + " " + d.slice(0, 4);
  const TYPE = { line: "LineSeries", area: "AreaSeries", base: "BaselineSeries", bars: "HistogramSeries" };
  const make = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };

  window.ZoomChart = function (host, opt) {
    const ranges = opt.ranges || {}, box = make("div", "zc"), bar = make("div", "controls zc-bar"), area = make("div", "bc-chart zc-area");
    host.replaceChildren(box); box.append(bar, area); area.style.minHeight = "0";
    let chart = null, panes = [], days = [], range = opt.range, full = false, tops = [], width = 0;

    function buttons() {
      bar.textContent = "";
      const add = (label, pressed, hint, click) => { const b = make("button", "btn", label); b.type = "button"; if (pressed != null) b.setAttribute("aria-pressed", String(pressed)); if (hint) { b.title = hint; if (label.length < 2) b.setAttribute("aria-label", hint); } b.addEventListener("click", click); bar.append(b); };
      Object.keys(ranges).forEach((k) => add(k, k === range, null, () => { range = k; buttons(); fit(); }));
      add("−", null, "Zoom out", () => step(1.4)); add("+", null, "Zoom in", () => step(1 / 1.4));
      if (!Object.keys(ranges).length) add("Show all", null, null, () => fit());
      add(full ? "Close full screen" : "Full screen", full, null, () => setFull(!full));
    }
    const ts = () => chart.timeScale();
    function fit() {
      if (!chart || !days.length) return;
      const m = ranges[range]; let from = 0;
      if (m) { const d = new Date(days[days.length - 1] + "T00:00Z"); d.setUTCMonth(d.getUTCMonth() - m); const iso = d.toISOString().slice(0, 10); from = Math.max(0, days.findIndex((x) => x >= iso)); }
      ts().setVisibleLogicalRange({ from: from - 0.5, to: days.length - 0.5 + (days.length - from) * 0.01 });
    }
    function step(f) { const v = chart && ts().getVisibleLogicalRange(); if (v) ts().setVisibleLogicalRange({ from: v.to - Math.max(5, (v.to - v.from) * f), to: v.to }); }
    function setFull(on) {
      full = on; box.classList.toggle("zc-full", on); root.classList.toggle("bc-noscroll", on); buttons(); draw(true);
      if (on) bar.lastChild.focus(); else box.scrollIntoView({ block: "center" });
    }
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && full) setFull(false); });

    function draw(keep) {
      if (!panes.length) return;
      if (!host.clientWidth) { width = 0; return; } // hidden tab: show() draws it
      const L = window.LightweightCharts, old = keep && chart ? ts().getVisibleLogicalRange() : null;
      if (chart) chart.remove();
      width = host.clientWidth;
      const small = width < 600, sum = panes.reduce((s, p) => s + p.h * (small ? 0.85 : 1), 0), need = sum + panes.length + 28;
      area.style.height = (full ? Math.max(innerHeight - area.getBoundingClientRect().top - 14, panes.length * 90 + 60) : need) + "px";
      const muted = css("--text-muted"), grid = css("--grid");
      chart = L.createChart(area, { autoSize: true,
        layout: { attributionLogo: false, background: { type: "solid", color: css("--surface-1") }, textColor: css("--text-secondary"), fontFamily: getComputedStyle(document.body).fontFamily, fontSize: 12, panes: { separatorColor: css("--border"), enableResize: false } },
        grid: { vertLines: { color: grid }, horzLines: { color: grid } }, rightPriceScale: { borderVisible: false, minimumWidth: 64 }, timeScale: { borderVisible: false, minBarSpacing: 0.02, fixLeftEdge: true, fixRightEdge: true },
        crosshair: { mode: 0, vertLine: { color: muted, labelBackgroundColor: "#126DA6" }, horzLine: { color: muted, labelBackgroundColor: "#126DA6" } },
        localization: { timeFormatter: opt.day || day }, handleScroll: { vertTouchDrag: false } });
      panes.forEach((p, i) => {
        p.lines.forEach((l, j) => {
          const c = css(l.color || "--blue"), up = css("--teal"), dn = css("--clay");
          const o = { priceLineVisible: false, lastValueVisible: !!l.tag, lineWidth: l.width || 2, lineStyle: l.dash ? 2 : 0, crosshairMarkerVisible: l.type !== "bars", priceFormat: { type: "custom", minMove: l.move || 0.01, formatter: l.axis || l.fmt } };
          if (l.type === "area") Object.assign(o, { lineColor: c, topColor: alpha(c, 0.03), bottomColor: alpha(c, 0.32), invertFilledArea: true });
          else if (l.type === "base") Object.assign(o, { baseValue: { type: "price", price: 0 }, topLineColor: up, topFillColor1: alpha(up, 0.3), topFillColor2: alpha(up, 0.04), bottomLineColor: dn, bottomFillColor1: alpha(dn, 0.04), bottomFillColor2: alpha(dn, 0.3) });
          else o.color = c;
          const s = chart.addSeries(L[TYPE[l.type || "line"]], o, i);
          s.setData(l.data.map(([time, value]) => (value == null ? { time } : l.type === "bars" ? { time, value, color: value >= 0 ? up : dn } : { time, value })));
          if (l.type === "base" && !j) s.createPriceLine({ price: 0, color: muted, lineWidth: 1, lineStyle: 2, axisLabelVisible: false });
          if (l.dots && L.createSeriesMarkers) L.createSeriesMarkers(s, l.dots.map((time) => ({ time, position: "inBar", shape: "circle", color: c, size: 0.5 })));
        });
        chart.priceScale("right", i).applyOptions({ scaleMargins: { top: p.lines.length > 3 || small ? 0.24 : 0.16, bottom: 0.06 } });
      });
      chart.panes().forEach((p, i) => p.setStretchFactor(panes[i].h));
      tops = panes.map(() => make("div", "bc-lab"));
      chart.subscribeCrosshairMove((p) => labels(p && p.point && p.time ? p.time : null));
      labels(null); if (old) ts().setVisibleLogicalRange(old); else fit(); attach(chart);
    }
    function attach(c) { // the library builds the panels a moment later
      if (c !== chart) return;
      const rows = c.panes().map((p) => p.getHTMLElement());
      if (rows.length < tops.length || rows.some((x) => !x)) return void requestAnimationFrame(() => attach(c));
      tops.forEach((e, i) => { const cell = rows[i].cells[1]; cell.style.position = "relative"; cell.append(e); });
    }
    function labels(t) {
      tops.forEach((e, i) => {
        e.textContent = ""; if (panes[i].title) e.append(make("b", "", panes[i].title));
        if (!i) e.append(make("span", "", (opt.day || day)(t || days[days.length - 1])));
        panes[i].lines.forEach((l) => {
          const v = t ? l.map.get(t) : (l.data[l.data.length - 1] || [])[1], s = make("span", "", (l.name ? l.name + " " : "") + (v == null ? "–" : l.fmt(v)));
          s.style.color = css(l.type === "base" || l.type === "bars" ? (v == null || !v ? "--text-secondary" : v > 0 ? "--teal" : "--clay") : l.color || "--blue"); e.append(s);
        });
      });
    }
    addEventListener("resize", () => { if (full || host.clientWidth !== width) draw(true); });
    new MutationObserver(() => draw(true)).observe(root, { attributes: true, attributeFilter: ["data-theme"] });
    buttons();
    return {
      set(p, keep) { const n = days.length, first = days[0]; panes = p; days = [...new Set(p.flatMap((x) => x.lines.flatMap((l) => l.data.map((d) => d[0]))))].sort(); p.forEach((x) => x.lines.forEach((l) => { l.map = new Map(l.data); })); draw(keep && n === days.length && first === days[0]); },
      show() { if (host.clientWidth !== width) draw(true); },
    };
  };
})();
