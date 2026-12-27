/* Shared parts of the Styles pages: header, theme, sortable table, filters and the stock chart. */
window.SP = (function () {
  "use strict";
  const root = document.documentElement;
  try { const t = localStorage.getItem("theme"); if (t) root.setAttribute("data-theme", t); } catch (e) {}
  const $ = (id) => document.getElementById(id);
  function el(tag, attrs, ...kids) {
    const e = document.createElement(tag);
    for (const k in attrs || {}) { if (k.startsWith("on")) e.addEventListener(k.slice(2), attrs[k]); else if (attrs[k] != null && attrs[k] !== false) e.setAttribute(k, attrs[k]); }
    kids.flat().forEach((c) => { if (c != null) e.append(c); });
    return e;
  }
  const MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
  const date = (d) => (d ? +d.slice(8, 10) + " " + MON[+d.slice(5, 7) - 1] + " " + d.slice(0, 4) : "–");
  const num = (v, n = 1) => (v == null || !isFinite(v) ? "–" : v.toLocaleString("en-IN", { minimumFractionDigits: n, maximumFractionDigits: n }));
  const pct = (v, n = 1) => { if (v == null || !isFinite(v)) return "–"; const t = v.toFixed(n); return +t === 0 ? (0).toFixed(n) + "%" : (v > 0 ? "+" : "") + t + "%"; };
  // rupees in lakh and crore
  const rs = (v) => (v == null ? "–" : v >= 1e7 ? num(v / 1e7, 1) + " Cr" : v >= 1e5 ? num(v / 1e5, 1) + " L" : num(v, 0));
  const sign = (v) => (v > 0 ? "up" : v < 0 ? "down" : "");
  const pctEl = (v, n = 1) => el("span", { class: v == null ? "" : sign(+v.toFixed(n)) }, pct(v, n));

  const PAGES = [["./", "Breadth"], ["scan.html", "Scanner"], ["journal.html", "Journal"], ["chart.html", "Chart"], null, /*PAGES*/
    ["lists.html", "Lists"],
    ["minervini.html", "Minervini"], ["oneil.html", "O'Neil"], ["stages.html", "Stages"], ["sectors.html", "Sectors"], ["today.html", "Day summary"], ["screener.html", "Screener"], ["brokers.html", "Brokers"], ["calendar.html", "Dividends"], ["tools.html", "Calculators"]];
  function header(title, page) {
    document.title = title + " · by Sagar";
    const themes = el("div", { class: "themes", role: "group", "aria-label": "Colour theme" });
    const mark = () => { const cur = root.getAttribute("data-theme") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
      [...themes.children].forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.t === cur))); };
    ["Light", "Dark", "Blue"].forEach((n) => themes.append(el("button", { type: "button", "data-t": n.toLowerCase(), onclick: () => {
      root.setAttribute("data-theme", n.toLowerCase()); try { localStorage.setItem("theme", n.toLowerCase()); } catch (e) {}
      mark(); if (chart.redraw) chart.redraw(); document.dispatchEvent(new Event("themechange"));
    } }, n)));
    mark();
    const nav = el("nav", { class: "nav", "aria-label": "Pages" }, PAGES.map((p) => (p ? el("a", { href: p[0], "aria-current": p[0] === page ? "page" : null }, p[1]) : el("span", { class: "gap" }))));
    document.querySelector(".wrap").prepend(el("header", {}, el("div", { class: "brand" }, el("h1", {}, title + " ", el("span", { class: "by" }, "· by Sagar")), el("p", { id: "updated" }, "Loading…"), nav), themes));
    document.querySelector(".wrap").append(el("footer", {}, "For education only, not investment advice. Prices are adjusted for bonus and right shares. Updated automatically after every trading day."));
    document.body.append(el("div", { class: "toast", id: "toast", role: "status" }));
  }
  function toast(t) { const x = $("toast"); x.textContent = t; x.classList.add("on"); clearTimeout(toast.t); toast.t = setTimeout(() => x.classList.remove("on"), 1800); }
  function load(name) {
    return fetch("data/" + name, { cache: "no-cache" }).then((r) => { if (!r.ok) throw new Error(name + " " + r.status); return r.json(); })
      .catch((e) => { $("updated").textContent = "Could not load the data. Check your internet and reload the page."; throw e; });
  }
  const copy = (rows) => navigator.clipboard.writeText(rows.map((x) => x.s).join(",")).then(() => toast(rows.length + " symbols copied"), () => toast("Copy was blocked by the browser"));

  /* Sortable table. cols: {k, t: title, get: row -> sort value, cell: row -> text or node, l: left aligned, tip} */
  function table(host, cols, opt) {
    const st = { sort: opt.sort, rows: [], sel: null };
    const val = (c, x) => (c.get ? c.get(x) : x[c.k]);
    function sorted() {
      const c = cols.find((q) => q.k === st.sort[0]) || cols[0], dir = st.sort[1];
      return [...st.rows].sort((a, b) => { const p = val(c, a), q = val(c, b); if (p == null) return q == null ? 0 : 1; if (q == null) return -1;
        return (typeof p === "string" ? p.localeCompare(q) : p - q) * dir; });
    }
    function draw() {
      host.textContent = "";
      if (!st.rows.length) { host.append(el("p", { class: "empty" }, opt.empty || "No stock passes these filters today. Try a lower turnover filter.")); return; }
      const head = el("tr", {}, cols.map((c) => { const on = st.sort[0] === c.k; const go = () => { st.sort = [c.k, on ? -st.sort[1] : c.l ? 1 : -1]; draw(); };
        return el("th", { class: (c.l ? "l " : "") + "sortable", title: c.tip, tabindex: 0, "aria-sort": on ? (st.sort[1] < 0 ? "descending" : "ascending") : null, onclick: go, onkeydown: (e) => { if (e.key === "Enter") go(); } }, c.t); }));
      const body = el("tbody", {}, sorted().map((x) => el("tr", { class: opt.pick ? "pick" : null, "data-s": x.s, tabindex: opt.pick ? 0 : null, "aria-selected": opt.pick ? String(x.s === st.sel) : null, onclick: () => { if (!opt.pick) return; pick(x); const d = $("detail"); if (d && innerWidth <= 1080) d.scrollIntoView({ behavior: "smooth", block: "start" }); } },
        cols.map((c) => el("td", { class: c.l ? "l" : null }, c.cell ? c.cell(x) : val(c, x) == null ? "–" : String(val(c, x)))))));
      host.append(el("table", {}, el("thead", {}, head), body));
    }
    function pick(x) { st.sel = x.s; host.querySelectorAll("tr.pick").forEach((r) => r.setAttribute("aria-selected", String(r.dataset.s === x.s))); opt.pick(x); }
    host.addEventListener("keydown", (e) => {
      const d = { ArrowDown: 1, ArrowUp: -1, Enter: 0 }[e.key], tr = e.target.closest("tr.pick"); if (d == null || !tr) return;
      const to = d > 0 ? tr.nextElementSibling : d < 0 ? tr.previousElementSibling : tr; if (!to) return;
      e.preventDefault(); to.focus(); pick(st.rows.find((x) => x.s === to.dataset.s));
    });
    return { set(rows) { st.rows = rows; draw(); if (opt.pick && rows.length && !rows.some((x) => x.s === st.sel)) pick(sorted()[0]); else if (opt.none && !rows.length) opt.none(); }, rows: sorted, pick, sort(k, d) { st.sort = [k, d]; } };
  }
  const secCol = { k: "sec", t: "Sector", l: 1, cell: (x) => el("span", { class: "sec" }, x.sec) };
  const stockCols = [
    { k: "s", t: "Stock", l: 1, cell: (x) => el("span", { class: "sym", title: x.n }, x.s) },
    { k: "c", t: "Price", cell: (x) => num(x.c, 1) },
    { k: "chg", t: "Day", cell: (x) => pctEl(x.chg) },
  ];
  /* Sector + turnover filters, remembered for all Styles pages */
  function filters(host, stocks, onchange) {
    let to = "1000000"; try { to = localStorage.getItem("sp_turnover") || to; } catch (e) {}
    const sec = el("select", { onchange }, el("option", { value: "" }, "All sectors"), [...new Set(stocks.map((x) => x.sec))].sort().map((s) => el("option", { value: s }, s)));
    const liq = el("select", { onchange: () => { try { localStorage.setItem("sp_turnover", liq.value); } catch (e) {} onchange(); } },
      [["0", "Any"], ["1000000", "Rs 10 lakh or more"], ["5000000", "Rs 50 lakh or more"], ["10000000", "Rs 1 crore or more"]].map(([v, t]) => el("option", { value: v }, t)));
    liq.value = to;
    host.append(el("label", {}, "Sector", sec), el("label", { title: "Average traded value a day, last 50 trading days" }, "Average turnover a day", liq));
    return (x) => (!sec.value || x.sec === sec.value) && x.to50 >= +liq.value;
  }

  /* ---- prices, same files and same bonus adjustment as the Chart page ---- */
  let priceJob = null;
  const cache = {};
  function prices() {
    return (priceJob = priceJob || Promise.all([fetch("data/prices.csv", { cache: "no-cache" }).then((r) => r.text()), fetch("data/adj.json", { cache: "no-cache" }).then((r) => r.json()).catch(() => ({}))]).then(([txt, adj]) => {
      const by = {};
      txt.split("\n").slice(1).forEach((l) => { const p = l.split(","); if (p.length < 8) return; const m = (by[p[1]] = by[p[1]] || new Map()), old = m.get(p[0]);
        if (!old || +p[7] > old[5]) m.set(p[0], [p[0], +p[2], +p[3], +p[4], +p[5], +p[7] || 0]); });
      return { by, adj };
    }));
  }
  function bars(s) {
    return (cache[s] = cache[s] || Promise.all([prices(), fetch("data/chart/" + encodeURIComponent(s) + ".json").then((r) => (r.ok ? r.json() : [])).catch(() => [])]).then(([P, h]) => {
      const m = new Map(h.map((x) => [x[0], x])); (P.by[s] || new Map()).forEach((x, d) => m.set(d, x));
      const ev = P.adj[s] || [];
      return [...m.values()].filter((x) => x[4] > 0).sort((a, b) => (a[0] < b[0] ? -1 : 1)).map((x) => {
        const f = ev.reduce((k, e) => (x[0] < e[0] ? k * e[1] : k), 1), c = x[4], o = x[1] || c;
        return { time: x[0], open: o * f, high: Math.max(x[2], o, c) * f, low: Math.min(x[3] || c, o, c) * f, close: c * f, volume: x[5] / f };
      });
    }));
  }
  const sma = (b, n) => { let s = 0; const out = []; b.forEach((x, i) => { s += x.close; if (i >= n) s -= b[i - n].close; if (i >= n - 1) out.push({ time: x.time, value: s / n }); }); return out; };
  function toWeeks(b) {
    const out = [];
    b.forEach((x) => { const w = Math.floor((Date.parse(x.time) / 864e5 + 4) / 7), p = out[out.length - 1];
      if (p && p.w === w) { p.high = Math.max(p.high, x.high); p.low = Math.min(p.low, x.low); p.close = x.close; p.volume += x.volume; } else out.push({ ...x, w }); });
    return out;
  }
  /* chart(host, symbol, {mas: [[length, colour]], lines: [[price, colour, title]], weekly, bars}) */
  function chart(host, s, o) {
    const ask = (chart.ask = (chart.ask || 0) + 1);
    chart.redraw = () => chart(host, s, o);
    bars(s).then((b) => {
      if (ask !== chart.ask) return;
      if (o.weekly) b = toWeeks(b);
      if (chart.now) { chart.now.remove(); chart.now = null; }
      host.textContent = "";
      if (!b.length) { host.append(el("p", { class: "empty" }, "No price history for " + s + " yet.")); return; }
      const css = getComputedStyle(root), g = (n) => css.getPropertyValue(n).trim(), L = window.LightweightCharts;
      const ch = (chart.now = L.createChart(host, { autoSize: true, layout: { background: { color: g("--surface-1") }, textColor: g("--text-secondary"), fontSize: 11, attributionLogo: true },
        grid: { vertLines: { visible: false }, horzLines: { color: g("--surface-2") } }, rightPriceScale: { borderColor: g("--border"), scaleMargins: { top: 0.06, bottom: 0.24 } },
        timeScale: { borderColor: g("--border"), rightOffset: 4 }, crosshair: { mode: 0 }, handleScroll: { mouseWheel: false }, handleScale: { mouseWheel: false } }));
      const vol = ch.addSeries(L.HistogramSeries, { priceScaleId: "v", priceFormat: { type: "volume" }, lastValueVisible: false, priceLineVisible: false });
      ch.priceScale("v").applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
      vol.setData(b.map((x) => ({ time: x.time, value: x.volume, color: x.close >= x.open ? "#08998166" : "#F2364566" })));
      const cs = ch.addSeries(L.CandlestickSeries, { upColor: "#089981", downColor: "#F23645", borderVisible: false, wickUpColor: "#089981", wickDownColor: "#F23645", priceLineVisible: false });
      cs.setData(b);
      (o.mas || []).forEach(([n, color]) => ch.addSeries(L.LineSeries, { color, lineWidth: 1.5, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false }).setData(sma(b, n)));
      (o.lines || []).forEach(([price, color, title]) => { if (price) cs.createPriceLine({ price, color, lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title }); });
      ch.timeScale().setVisibleLogicalRange({ from: b.length - (o.bars || 150), to: b.length + 4 });
    }).catch(() => { if (ask === chart.ask) host.replaceChildren(el("p", { class: "empty" }, "The chart could not load. Click the stock again to retry.")); });
  }
  /* Simple line chart that follows the theme. series: () => [{type, data, ...options}], built with the current colours */
  function lines(host, series, o) {
    let ch = null;
    const css = (n) => getComputedStyle(root).getPropertyValue(n).trim(), L = window.LightweightCharts;
    function draw() {
      if (ch) ch.remove();
      ch = L.createChart(host, { autoSize: true, layout: { background: { color: css("--surface-1") }, textColor: css("--text-secondary"), fontSize: 11, attributionLogo: true },
        grid: { vertLines: { visible: false }, horzLines: { color: css("--surface-2") } }, rightPriceScale: { borderColor: css("--border") }, timeScale: { borderColor: css("--border") },
        handleScroll: { mouseWheel: false }, handleScale: { mouseWheel: false }, ...(o || {}) });
      series(css).forEach(({ type, data, ...rest }) => ch.addSeries(L[type || "LineSeries"], { lineWidth: 2, priceLineVisible: false, ...rest }).setData(data));
      ch.timeScale().fitContent();
    }
    draw(); document.addEventListener("themechange", draw);
  }
  const legend = (items) => el("div", { class: "legend" }, items.map(([c, t]) => el("span", {}, el("i", { style: "background:" + c }), t)));
  /* Right-hand panel: name, price, chart, then anything the page adds */
  function detail(host, x, o, ...more) {
    const box = el("div", { class: "chart" }, el("p", { class: "empty" }, "Loading chart…"));
    host.replaceChildren(el("div", { class: "d-head" }, el("div", {}, el("h3", {}, x.s), el("span", { class: "muted" }, x.n + " · " + x.sec)), el("div", { class: "px" }, "Rs " + num(x.c, 1) + " ", pctEl(x.chg))),
      box, legend([...(o.mas || []).map(([n, c]) => [c, n + (o.weekly ? "-week" : "-day") + " average"]), ...(o.lines || []).filter((l) => l[0]).map((l) => [l[1], l[2]])]),
      ...more.filter(Boolean), el("div", { class: "actions" }, el("a", { class: "btn", style: "text-decoration:none", href: "chart.html?s=" + encodeURIComponent(x.s) }, "Open full chart")));
    chart(box, x.s, o);
  }
  const checks = (list) => el("ul", { class: "checks" }, list.map(([t, ok, v]) => el("li", {}, t, el("b", { class: ok == null ? "" : ok ? "up" : "down" }, v != null ? v : ok ? "✓ Yes" : "✗ No"))));
  const STATE = { zone: ["In buy zone", "good"], near: ["Near pivot", "mid"], base: ["In base", ""], extended: ["Extended", "bad"], failed: ["Failed breakout", "bad"] };
  const stateTag = (b) => (b ? el("span", { class: "tag " + STATE[b.state][1] }, STATE[b.state][0]) : "–");
  return { $, el, date, num, pct, rs, sign, pctEl, header, toast, load, copy, table, stockCols, secCol, filters, bars, chart, detail, lines, checks, legend, stateTag, STATE };
})();
