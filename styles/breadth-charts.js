/* "Breadth charts" section on the NEPSE Breadth page (breadth.html): the NEPSE index on top and one panel
   below it for each breadth indicator that is switched on. Data: data/breadth_chart.json (scripts/update.py). */
(function () {
  "use strict";
  const sec = document.getElementById("bcharts");
  if (!sec) return;
  const $ = (id) => document.getElementById(id);
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const alpha = (hex, a) => { const n = parseInt(hex.slice(1), 16); return "rgba(" + (n >> 16) + "," + ((n >> 8) & 255) + "," + (n & 255) + "," + a + ")"; };
  const day = (d) => d.slice(8, 10) + "/" + d.slice(5, 7) + "/" + d.slice(0, 4);
  const plain = (n) => (v) => v.toLocaleString("en-IN", { minimumFractionDigits: n, maximumFractionDigits: n }).replace("-", "−");
  const plus = (v) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toLocaleString("en-IN");
  const pct = (v) => v.toFixed(1) + "%";

  // colours are names of the site's colour variables, so they follow Light / Dark / Blue
  // lines: [data key, colour, label]; base: green above this value, red below (flip = the other way round)
  const above = (n, k, use) => ({ name: "Above " + n + "-day average", title: "Stocks above their " + n + "-day average", kind: "area", lines: [[k, "--series-1"]], fmt: pct, range: [0, 100], marks: [50],
    text: "Share of stocks trading above their own " + n + "-day average. " + use });
  const IND = {
    p20: above(20, "p20", "It reacts first when the market turns. Near 0% the market is washed out; near 100% it is stretched."),
    p50: above(50, "p50", "It confirms the short to medium trend: over 50% means most stocks are in an uptrend."),
    p200: above(200, "p200", "It shows the long trend and moves slowly."),
    net52: { name: "Net new highs", title: "52-week highs minus lows", kind: "base", base: 0, lines: [["net52"]], fmt: plus,
      text: "Stocks at a new 52-week high minus stocks at a new 52-week low. Above zero, more stocks are breaking out than breaking down." },
    adLine: { name: "A/D line", title: "Advance/decline line", kind: "line", lines: [["adLine", "--series-1"]], fmt: plus,
      text: "Running total of rising stocks minus falling stocks. Watch for NEPSE making a new high while this line does not: fewer stocks are carrying the index." },
    adRatio: { name: "A/D ratio", title: "Advance/decline ratio", kind: "base", base: 1, log: true, lines: [["adRatio"]], fmt: plain(2),
      text: "Rising stocks divided by falling stocks for the day. 2.00 means two stocks rose for each one that fell; 0.50 is the opposite." },
    adVol: { name: "A/D volume line", title: "Advance/decline volume line, million shares", kind: "line", lines: [["adVol", "--series-1"]], fmt: plain(1),
      text: "Running total of shares traded in rising stocks minus shares traded in falling stocks. Rising means the volume is on the buying side." },
    arms: { name: "Arms index", title: "Arms index (TRIN)", kind: "base", base: 1, flip: true, log: true, lines: [["arms"]], fmt: plain(2),
      text: "A/D ratio divided by the up/down volume ratio. Below 1.00, volume is going into the rising stocks (green); above 1.00, into the falling ones (red)." },
    bands: { name: "NEPSE bands", title: "NEPSE bands", kind: "line", lines: [["macd", "--series-1", "MACD"], ["macdUp", "--teal", "Upper"], ["macdMid", "--text-muted", "Middle"], ["macdLow", "--clay", "Lower"]], fmt: plain(1),
      text: "MACD of the NEPSE index inside its own 200-day Bollinger bands. Near the upper band the index is stretched; near the lower band it is sold off." },
    disp: { name: "Momentum dispersion", title: "Stocks up or down 20%+ in 60 market days", kind: "line", lines: [["upQ", "--teal", "Up 20%+"], ["dnQ", "--clay", "Down 20%+"]], fmt: plain(0),
      text: "How many stocks gained more than 20% in the last quarter against how many lost more than 20%." },
  };
  const RANGES = { "3M": 62, "6M": 125, "1Y": 250, "3Y": 750, All: Infinity };
  const KEY = "breadthCharts";
  const st = { on: ["p20", "p50", "net52"], range: "1Y" };
  try {
    const s = JSON.parse(localStorage.getItem(KEY) || "{}");
    if (Array.isArray(s.on) && s.on.some((k) => IND[k])) st.on = s.on.filter((k) => IND[k]);
    if (RANGES[s.range]) st.range = s.range;
  } catch (e) {}
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(st)); } catch (e) {} };
  // panels always follow the order of the buttons
  const shown = () => Object.keys(IND).filter((k) => st.on.includes(k));

  let D = null, chart = null, full = false, tops = [];
  const host = $("bc-chart");
  const PRICE_H = () => (host.clientWidth < 600 ? 250 : 330), PANEL_H = 150, AXIS_H = 28;

  function button(box, label, pressed, click, hint) {
    const b = document.createElement("button");
    b.className = "btn"; b.type = "button"; b.textContent = label;
    if (pressed != null) b.setAttribute("aria-pressed", String(pressed));
    if (hint) { b.title = hint; if (label.length < 2) b.setAttribute("aria-label", hint); }
    b.addEventListener("click", click); box.appendChild(b);
  }
  function controls() {
    const a = $("bc-ind"), r = $("bc-range");
    a.textContent = r.textContent = "";
    Object.keys(IND).forEach((k) => button(a, IND[k].name, st.on.includes(k), () => {
      const off = st.on.includes(k);
      if (off && st.on.length === 1) return;          // always keep one panel
      st.on = off ? st.on.filter((x) => x !== k) : st.on.concat(k);
      save(); controls(); draw(true);
    }, IND[k].text));
    Object.keys(RANGES).forEach((k) => button(r, k, k === st.range, () => { st.range = k; save(); controls(); zoom(); }));
    button(r, "−", null, () => step(1.4), "Zoom out");
    button(r, "+", null, () => step(1 / 1.4), "Zoom in");
    button(r, "↺ Reset", null, () => draw(), "Back to the normal view of the chosen range: zoom, position and price scale");
    button(r, full ? "Close full screen" : "Full screen", full, () => setFull(!full));
  }
  function zoom() {
    if (!chart) return;
    const n = D.date.length;
    chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, n - RANGES[st.range]) - 0.5, to: n + 1.5 });
  }

  function step(f) {   // zoom buttons: more or fewer days, the newest day on screen stays where it is
    const v = chart && chart.timeScale().getVisibleLogicalRange();
    if (v) chart.timeScale().setVisibleLogicalRange({ from: v.to - Math.max(10, (v.to - v.from) * f), to: v.to });
  }
  function setFull(on) {
    full = on;
    sec.classList.toggle("bc-full", on); document.documentElement.classList.toggle("bc-noscroll", on);
    controls(); draw(true);
    if (!on) sec.scrollIntoView();
  }
  document.addEventListener("keydown", (ev) => { if (ev.key === "Escape" && full) setFull(false); });

  function draw(keepZoom) {
    if (!D) return;
    const LW = LightweightCharts, keys = shown();
    const old = keepZoom && chart ? chart.timeScale().getVisibleLogicalRange() : null;
    if (chart) chart.remove();
    const natural = PRICE_H() + keys.length * (PANEL_H + 1) + AXIS_H;
    // full screen: everything on one screen, unless the panels would get too small to read
    host.style.height = (full ? Math.max(innerHeight - host.getBoundingClientRect().top - sec.scrollTop - 14, 230 + keys.length * 100) : natural) + "px";
    const up = css("--teal"), dn = css("--clay"), blue = css("--series-1"), muted = css("--text-muted"), grid = css("--grid");
    chart = LW.createChart(host, {
      autoSize: true,
      layout: { attributionLogo: false, background: { type: "solid", color: css("--surface-1") }, textColor: css("--text-secondary"), fontFamily: getComputedStyle(document.body).fontFamily, fontSize: 12,
        panes: { separatorColor: css("--border"), enableResize: false } },
      grid: { vertLines: { color: grid }, horzLines: { color: grid } },
      rightPriceScale: { borderVisible: false, minimumWidth: 64 }, timeScale: { borderVisible: false, minBarSpacing: 0.1 },
      crosshair: { mode: 0, vertLine: { color: muted, labelBackgroundColor: "#126DA6" }, horzLine: { color: muted, labelBackgroundColor: "#126DA6" } },
      localization: { timeFormatter: day },
      handleScroll: { vertTouchDrag: false },   // wheel and pinch zoom, drag moves; a finger moving up or down still scrolls the page
    });
    // ratios are drawn as powers of two, so 2.00 and 0.50 are equally far from 1.00
    const points = (k, log) => D.date.map((t, i) => { const v = D[k][i]; return v == null || (log && v <= 0) ? { time: t } : { time: t, value: log ? Math.log2(v) : v }; });
    const quiet = { priceLineVisible: false, lastValueVisible: false };

    // NEPSE: turnover bars at the bottom, a line for the older closes, candles where NEPSE gives open, high and low
    const last = D.close.length - 1;
    const rose = (i) => i < 1 || D.close[i] == null || D.close[i - 1] == null || D.close[i] >= D.close[i - 1];
    const vol = chart.addSeries(LW.HistogramSeries, { ...quiet, priceScaleId: "vol", priceFormat: { type: "volume" } });
    vol.setData(D.date.map((t, i) => (D.turnover[i] == null ? { time: t } : { time: t, value: D.turnover[i], color: alpha(rose(i) ? up : dn, 0.35) })));
    vol.priceScale().applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });
    const first = D.open.findIndex((v) => v != null);
    const line = chart.addSeries(LW.LineSeries, { ...quiet, color: blue, lineWidth: 2, lastValueVisible: first < 0, crosshairMarkerVisible: first < 0 });
    line.setData(D.date.map((t, i) => (D.close[i] == null || (first >= 0 && i > first) ? { time: t } : { time: t, value: D.close[i] })));
    if (first >= 0) {
      const candles = chart.addSeries(LW.CandlestickSeries, { priceLineStyle: 2, upColor: up, downColor: dn, borderVisible: false, wickUpColor: up, wickDownColor: dn });
      candles.setData(D.date.map((t, i) => (i < first || D.close[i] == null ? { time: t }
        : D.open[i] == null ? { time: t, open: D.close[i], high: D.close[i], low: D.close[i], close: D.close[i] }
          : { time: t, open: D.open[i], high: D.high[i], low: D.low[i], close: D.close[i] })));
    }
    chart.priceScale("right", 0).applyOptions({ scaleMargins: { top: host.clientWidth < 600 ? 0.2 : 0.14, bottom: 0.22 } });

    keys.forEach((k, n) => {
      const d = IND[k], pane = n + 1, base = d.log ? Math.log2(d.base) : d.base;
      const axis = d.log ? (v) => d.fmt(2 ** v) : d.range ? (v) => (v < d.range[0] || v > d.range[1] ? "" : d.fmt(v)) : d.fmt;
      d.lines.forEach(([key, colour], j) => {
        const opt = { priceLineVisible: false, lineWidth: 2, priceFormat: { type: "custom", minMove: 0.01, formatter: axis } };
        if (d.range) opt.autoscaleInfoProvider = () => ({ priceRange: { minValue: d.range[0], maxValue: d.range[1] } });
        let s;
        if (d.kind === "area") {
          const c = css(colour);
          s = chart.addSeries(LW.AreaSeries, { ...opt, lineColor: c, topColor: alpha(c, 0.32), bottomColor: alpha(c, 0.04) }, pane);
        } else if (d.kind === "base") {
          const hi = d.flip ? dn : up, lo = d.flip ? up : dn;
          s = chart.addSeries(LW.BaselineSeries, { ...opt, baseValue: { type: "price", price: base }, topLineColor: hi, topFillColor1: alpha(hi, 0.3), topFillColor2: alpha(hi, 0.04),
            bottomLineColor: lo, bottomFillColor1: alpha(lo, 0.04), bottomFillColor2: alpha(lo, 0.3) }, pane);
        } else s = chart.addSeries(LW.LineSeries, { ...opt, color: css(colour), lineWidth: j && k === "bands" ? 1 : 2 }, pane);
        s.setData(points(key, d.log));
        if (!j) (d.marks || (d.kind === "base" ? [base] : [])).forEach((price) => s.createPriceLine({ price, color: muted, lineWidth: 1, lineStyle: 2, axisLabelVisible: false }));
      });
      chart.priceScale("right", pane).applyOptions({ scaleMargins: { top: 0.2, bottom: 0.08 } });
    });
    chart.panes().forEach((p, i) => p.setStretchFactor(i ? PANEL_H : PRICE_H()));

    // name and values sit inside each panel, at its top left, and follow the cursor
    tops = ["nepse"].concat(keys).map((k) => { const e = document.createElement("div"); e.className = "bc-lab"; e.dataset.k = k; return e; });
    chart.subscribeCrosshairMove((p) => { const i = p && p.point ? Math.round(p.logical) : last; labels(i >= 0 && i <= last ? i : last); });
    if (old) chart.timeScale().setVisibleLogicalRange(old); else zoom();
    labels(last); attach(chart);
  }
  function attach(c) {   // the library builds the panels a moment later, so try again until each one is there
    if (c !== chart) return;
    const rows = c.panes().map((p) => p.getHTMLElement());
    if (rows.length < tops.length || rows.some((x) => !x)) return void requestAnimationFrame(() => attach(c));
    tops.forEach((e, i) => { const cell = rows[i].cells[1]; cell.style.position = "relative"; cell.appendChild(e); });
  }
  function labels(i) {
    tops.forEach((e) => {
      const k = e.dataset.k, bit = (text, colour, tag) => { const s = document.createElement(tag || "span"); s.textContent = text; if (colour) s.style.color = css(colour); e.appendChild(s); };
      e.textContent = "";
      if (k === "nepse") {
        const c = D.close[i], p = i ? D.close[i - 1] : null;
        bit("NEPSE", null, "b"); bit(day(D.date[i]));
        if (c == null) return;
        const colour = p == null || c >= p ? "--teal" : "--clay", f = plain(2);
        if (D.open[i] != null && host.clientWidth >= 600) bit("O " + f(D.open[i]) + "  H " + f(D.high[i]) + "  L " + f(D.low[i]), null);
        bit("C " + f(c), colour);
        if (p) bit((c >= p ? "+" : "−") + f(Math.abs(c - p)) + " (" + (c >= p ? "+" : "−") + Math.abs((c / p - 1) * 100).toFixed(2) + "%)", colour);
        if (D.turnover[i] != null) bit("Turnover " + D.turnover[i].toFixed(2) + " arba");
        return;
      }
      const d = IND[k];
      bit(d.title, null, "b");
      d.lines.forEach(([key, colour, name]) => {
        const v = D[key][i], tone = d.kind === "base" && v != null ? (v === d.base ? null : (v > d.base) !== !!d.flip ? "--teal" : "--clay") : colour;
        bit((name ? name + " " : "") + (v == null ? "–" : d.fmt(v)), tone);
      });
    });
  }

  // the chart library and the data load only when the section comes near the screen
  let started = false;
  function start() {
    if (started) return;
    started = true;
    const lib = new Promise((ok, bad) => { const s = document.createElement("script"); s.src = "vendor/lightweight-charts.standalone.production.js"; s.onload = ok; s.onerror = () => bad(new Error("chart library")); document.head.appendChild(s); });
    const data = fetch("data/breadth_chart.json", { cache: "no-cache" }).then((r) => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); });
    Promise.all([data, lib]).then(([j]) => {
      D = j; host.textContent = ""; draw();
      let w = innerWidth; window.addEventListener("resize", () => { if (full || innerWidth !== w) { w = innerWidth; draw(true); } });
      new MutationObserver(() => draw(true)).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    }).catch((e) => { host.textContent = "Could not load the charts (" + e.message + "). Try refreshing."; });
  }
  controls();
  new IntersectionObserver((es, ob) => { if (es.some((x) => x.isIntersecting)) { ob.disconnect(); start(); } }, { rootMargin: "800px" }).observe(sec);
})();
