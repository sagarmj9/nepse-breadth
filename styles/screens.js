/* Shared screener (TradingView-style filter chips). Used by screener.html and the Screener panel on chart.html,
   so both always give the same stocks. Rules are [key, op, value]; saved screens live in localStorage "sp_screens". */
(function () {
  const ret = (n) => (x) => (x.ret ? x.ret[n] : null), ma = (n) => (x) => (x.ma ? x.ma[n] : null);
  const Z = (k) => (x) => (x.z ? x.z[k] : null), pc = (a, b) => (a != null && b ? (a / b - 1) * 100 : null);
  const P = (l, op, v) => [l, op, v];
  const CHG = [P("Above 30%", ">=", 30), P("Above 20%", ">=", 20), P("Above 10%", ">=", 10), P("Above 5%", ">=", 5), P("0% to 5%", "rng", [0, 5]), P("Above 0%", ">=", 0),
    P("Below 0%", "<=", 0), P("−5% to 0%", "rng", [-5, 0]), P("Below −5%", "<=", -5), P("Below −10%", "<=", -10), P("Below −20%", "<=", -20)];
  const SMALL = [P("Above 5%", ">=", 5), P("Above 3%", ">=", 3), P("Above 1%", ">=", 1), P("Above 0%", ">=", 0), P("Below 0%", "<=", 0), P("Below −1%", "<=", -1), P("Below −3%", "<=", -3)];
  const MAD = [P("Above it", ">=", 0), P("0% to 5% above", "rng", [0, 5]), P("0% to 10% above", "rng", [0, 10]), P("More than 10% above", ">=", 10), P("More than 20% above", ">=", 20), P("Below it", "<=", 0), P("0% to 5% below", "rng", [-5, 0]), P("More than 10% below", "<=", -10)];
  const FH = [P("At the high", ">=", -0.5), P("Within 5%", ">=", -5), P("Within 10%", ">=", -10), P("Within 15%", ">=", -15), P("Within 25%", ">=", -25), P("More than 25% below", "<=", -25), P("More than 50% below", "<=", -50)];
  const FL = [P("More than 100% above", ">=", 100), P("More than 50% above", ">=", 50), P("More than 30% above", ">=", 30), P("Within 10%", "<=", 10), P("Within 5%", "<=", 5)];
  const VX = [P("Above 5×", ">=", 5), P("Above 3×", ">=", 3), P("Above 2×", ">=", 2), P("Above 1.5×", ">=", 1.5), P("Above 1×", ">=", 1), P("Below 1×", "<=", 1), P("Below 0.5×", "<=", 0.5)];
  const VOL = [P("Above 1 M", ">=", 1e6), P("Above 500 K", ">=", 5e5), P("Above 100 K", ">=", 1e5), P("Above 50 K", ">=", 5e4), P("Above 10 K", ">=", 1e4), P("Below 10 K", "<=", 1e4)];
  const RS = [P("90 or more", ">=", 90), P("80 or more", ">=", 80), P("70 or more", ">=", 70), P("50 or more", ">=", 50), P("Below 50", "<=", 50)];
  // fields: [name, value, unit, starting value, starting direction, category, ready ranges]; list fields: [name, value, null, choices, -, category]
  const F = {
    c: ["Price", (x) => x.c, "Rs", 200, ">=", "Price & volume", [P("Above 2000", ">=", 2000), P("Above 1000", ">=", 1000), P("Above 500", ">=", 500), P("Above 200", ">=", 200), P("Below 500", "<=", 500), P("Below 200", "<=", 200)]],
    chg: ["Change today", (x) => x.chg, "%", 3, ">=", "Price & volume", CHG], ofo: ["Change from open", (x) => (x.z ? pc(x.z.c, x.z.o) : null), "%", 2, ">=", "Price & volume", SMALL],
    gap: ["Gap at open", Z("gap"), "%", 2, ">=", "Price & volume", SMALL], cpos: ["Close in day's range", (x) => (x.z && x.z.h > x.z.l ? ((x.z.c - x.z.l) / (x.z.h - x.z.l)) * 100 : null), "%", 75, ">=", "Price & volume", [P("Top quarter (strong close)", ">=", 75), P("Top half", ">=", 50), P("Bottom half", "<=", 50), P("Bottom quarter (weak close)", "<=", 25)]],
    vol: ["Volume today", Z("v"), "shares", 1e5, ">=", "Price & volume", VOL], va50: ["Average volume, 50 days", Z("va50"), "shares", 1e5, ">=", "Price & volume", VOL],
    vx: ["Volume today vs 50-day average", (x) => x.vx, "×", 1.5, ">=", "Price & volume", VX], rv10: ["Volume today vs 10-day average", (x) => (x.z && x.z.va10 ? x.z.v / x.z.va10 : null), "×", 1.5, ">=", "Price & volume", VX],
    to: ["Turnover today", (x) => (x.to == null ? null : x.to / 1e5), "lakh", 100, ">=", "Price & volume", [P("Above Rs 1 crore", ">=", 100), P("Above Rs 50 lakh", ">=", 50), P("Above Rs 10 lakh", ">=", 10), P("Below Rs 10 lakh", "<=", 10)]],
    to50: ["Average turnover, 50 days", (x) => (x.to50 == null ? null : x.to50 / 1e5), "lakh", 100, ">=", "Price & volume", [P("Above Rs 1 crore", ">=", 100), P("Above Rs 50 lakh", ">=", 50), P("Above Rs 10 lakh", ">=", 10)]],
    r5: ["Change, 1 week", ret("5"), "%", 5, ">=", "Performance", CHG], p10: ["Change, 2 weeks", Z("p10"), "%", 5, ">=", "Performance", CHG], r20: ["Change, 1 month", ret("20"), "%", 10, ">=", "Performance", CHG],
    r60: ["Change, 3 months", ret("60"), "%", 20, ">=", "Performance", CHG], r125: ["Change, 6 months", ret("125"), "%", 30, ">=", "Performance", CHG], pytd: ["Change, this year", Z("pytd"), "%", 20, ">=", "Performance", CHG],
    r250: ["Change, 1 year", ret("250"), "%", 50, ">=", "Performance", [P("Above 100%", ">=", 100), ...CHG]], upd: ["Up or down days in a row", Z("upd"), "days", 3, ">=", "Performance", [P("Up 5+ days", ">=", 5), P("Up 3+ days", ">=", 3), P("Up today", ">=", 1), P("Down today", "<=", -1), P("Down 3+ days", "<=", -3)]],
    m10: ["From 10-day average", ma("10"), "%", 0, ">=", "Moving averages", MAD], m20: ["From 20-day average", ma("20"), "%", 0, ">=", "Moving averages", MAD], m50: ["From 50-day average", ma("50"), "%", 0, ">=", "Moving averages", MAD],
    m150: ["From 150-day average", ma("150"), "%", 0, ">=", "Moving averages", MAD], m200: ["From 200-day average", ma("200"), "%", 0, ">=", "Moving averages", MAD],
    fh: ["From 52-week high", (x) => x.fh, "%", -15, ">=", "Highs & lows", FH], fl: ["Above 52-week low", (x) => x.fl, "%", 30, ">=", "Highs & lows", FL],
    fh20: ["From 1-month high", (x) => (x.z ? pc(x.z.c, x.z.hh20) : null), "%", -5, ">=", "Highs & lows", FH], fh60: ["From 3-month high", (x) => (x.z ? pc(x.z.c, x.z.hh60) : null), "%", -10, ">=", "Highs & lows", FH],
    fh120: ["From 6-month high", (x) => (x.z ? pc(x.z.c, x.z.hh120) : null), "%", -10, ">=", "Highs & lows", FH], fl20: ["Above 1-month low", (x) => (x.z ? pc(x.z.c, x.z.ll20) : null), "%", 10, ">=", "Highs & lows", FL],
    adr: ["ADR (average daily range)", (x) => x.adr, "%", 3, ">=", "Volatility", [P("Above 5%", ">=", 5), P("Above 4%", ">=", 4), P("Above 3%", ">=", 3), P("Below 3%", "<=", 3), P("Below 2%", "<=", 2)]],
    atr: ["ATR % (14 days)", Z("atr"), "%", 3, ">=", "Volatility", [P("Above 5%", ">=", 5), P("Above 3%", ">=", 3), P("Below 3%", "<=", 3), P("Below 2%", "<=", 2)]],
    rng: ["Day's range", Z("rng"), "%", 5, ">=", "Volatility", [P("Above 8%", ">=", 8), P("Above 5%", ">=", 5), P("Below 2% (tight day)", "<=", 2), P("Below 1%", "<=", 1)]],
    sqd: ["Squeeze (days)", Z("sqd"), "days", 1, ">=", "Volatility", [P("In a squeeze now", ">=", 1), P("Squeezing 5+ days", ">=", 5), P("Squeezing 10+ days", ">=", 10), P("Not in a squeeze", "<=", 0)],
      "Squeeze = the Bollinger Bands (20, 2) are within 10% of their narrowest in the last 120 days (about 6 months). The number is how many days in a row."],
    bbw: ["Bollinger Band width", Z("bbw"), "%", 5, "<=", "Volatility", [P("Below 3% (very tight)", "<=", 3), P("Below 5%", "<=", 5), P("Below 8%", "<=", 8), P("Above 15% (wide)", ">=", 15)],
      "Width = (upper band − lower band) ÷ middle band, for Bollinger Bands (20, 2)."],
    tight: ["5-day closing range", (x) => x.tight, "%", 3, "<=", "Volatility", [P("Below 2%", "<=", 2), P("Below 3%", "<=", 3), P("Below 5%", "<=", 5), P("Above 10%", ">=", 10)]],
    rs: ["RS rating", (x) => x.rs, "", 80, ">=", "Trend & strength", RS], sr: ["Sector rank (1 = strongest)", (x) => x.sr, "", 4, "<=", "Trend & strength", [P("Top 3 sectors", "<=", 3), P("Top 5 sectors", "<=", 5), P("Bottom 3", ">=", 10)]],
    mrs: ["Relative strength to NEPSE", (x) => (x.st ? x.st.rs : null), "%", 0, ">=", "Trend & strength", MAD], n8: ["Minervini checks", (x) => (x.tt ? x.tt.reduce((a, b) => a + b, 0) : null), "of 8", 7, ">=", "Trend & strength", [P("All 8", ">=", 8), P("7 or more", ">=", 7), P("6 or more", ">=", 6)]],
    stw: ["Weeks in this stage", (x) => (x.st ? x.st.wk : null), "", 6, "<=", "Trend & strength", [P("New (1-3 weeks)", "<=", 3), P("6 weeks or less", "<=", 6), P("More than 10 weeks", ">=", 10)]],
    ud: ["Up/down volume, 50 days", (x) => x.ud, "×", 1.2, ">=", "Trend & strength", [P("Above 1.5×", ">=", 1.5), P("Above 1.2×", ">=", 1.2), P("Above 1×", ">=", 1), P("Below 1×", "<=", 1)]],
    days: ["Trading days since listing", (x) => x.days, "", 125, "<=", "Security info", [P("Last 6 months (IPO)", "<=", 125), P("Last year", "<=", 250), P("More than a year", ">=", 250)]],
    st: ["Stage", (x) => (x.st ? String(x.st.s) : ""), null, [["1", "1, bottoming"], ["2", "2, rising"], ["3", "3, topping"], ["4", "4, falling"]], null, "Trend & strength"],
    mb: ["Minervini base", (x) => (x.mb ? x.mb.type : ""), null, ["VCP", "Flat base", "Power play"].map((t) => [t, t]), null, "Patterns"],
    ob: ["O'Neil base", (x) => (x.ob ? x.ob.type : ""), null, ["Cup with handle", "Double bottom", "Flat base"].map((t) => [t, t]), null, "Patterns"],
    cdl: ["Candle today", (x) => x.cdl || "", null, ["Bullish engulfing", "Hammer", "Inverted hammer", "Full-body up", "Inside day", "Doji", "Bearish engulfing", "Shooting star", "Hanging man", "Full-body down"].map((t) => [t, t]), null, "Patterns"],
    sec: ["Sector", (x) => x.sec || "", null, [], null, "Security info"],
  };
  // special filters (own editors)
  const MAO = [["c", "Price"], ...[5, 10, 20, 50, 100, 150, 200].map((n) => ["s" + n, "SMA " + n]), ...[9, 10, 20, 21, 50, 200].map((n) => ["e" + n, "EMA " + n])];
  const MAN = Object.fromEntries(MAO);
  const CMP = [["gt", "Above"], ["lt", "Below"], ["xa", "Crosses above"], ["xb", "Crosses below"], ["gtp", "Above by at least"], ["ltp", "Below by at least"], ["near", "Within"]];
  const HLO = [[5, "5 days"], [10, "2 weeks"], [20, "1 month"], [60, "3 months"], [120, "6 months"], [250, "52 weeks"], [0, "All time"]];
  const SP = {
    ma: ["Moving average", "Moving averages"], nh: ["New high", "Highs & lows"], nl: ["New low", "Highs & lows"], manas: ["Sagar scan", "Sagar scans"],
  };
  // Sagar's Manas scans: same tests as scan.html (needs the stocks.json fields hi, a50, a200, rsm, rsl)
  const MANAS = [
    ["New 1-month high", (x) => x.hi.includes(20) && x.a50 === true && x.a200 === true], ["New 3-month high", (x) => x.hi.includes(60) && x.a50 === true && x.a200 === true],
    ["New 6-month high", (x) => x.hi.includes(120) && x.a50 === true && x.a200 === true], ["New 52-week high", (x) => x.hi.includes(250)],
    ["Up 20%+ in 1 month", (x) => x.ret["20"] != null && x.ret["20"] >= 20], ["Up 30%+ in 3 months", (x) => x.ret["60"] != null && x.ret["60"] >= 30], ["Up 100%+ in 1 year", (x) => x.ret["250"] != null && x.ret["250"] >= 100],
    ["RS rating 80+", (x) => x.rs != null && x.rs >= 80], ["RS 20MA", (x) => x.rsm === true], ["RS Line", (x) => x.rsl === true],
    ["IPO, last 6 months", (x) => x.days != null && x.days <= 125], ["Raging Bulls", (x) => x.chg != null && x.chg >= 3 && x.vx != null && x.vx >= 3],
  ];
  const MF = Object.fromEntries(MANAS);
  const READY = {
    "Strong and quiet": [["rs", ">=", 80], ["m50", ">=", 0], ["tight", "<=", 3], ["fh", ">=", -15]], "Pullback in an uptrend": [["st", "=", "2"], ["m20", "<=", 0], ["m50", ">=", 0]], "High volume push": [["chg", ">=", 3], ["vx", ">=", 2]],
    "Fast movers": [["adr", ">=", 4], ["r20", ">=", 15]], "Leader in a strong sector": [["rs", ">=", 80], ["sr", "<=", 3], ["fh", ">=", -10]], "Young stocks": [["days", "<=", 250], ["m20", ">=", 0]], "New stage 2": [["st", "=", "2"], ["stw", "<=", 6]],
    "Golden cross today": [["ma", "xa", ["s50", "s200"]]], "Price crosses above 20 SMA": [["ma", "xa", ["c", "s20"]]], "Above 10, 20, 50 and 200 SMA": [["ma", "gt", ["c", "s10"]], ["ma", "gt", ["c", "s20"]], ["ma", "gt", ["c", "s50"]], ["ma", "gt", ["c", "s200"]]],
    "Gap up on volume": [["gap", ">=", 2], ["vx", ">=", 1.5]], "Tight day near the high": [["rng", "<=", 2], ["fh", ">=", -10]],
  };
  // other styles, kept under their own names (not Manas)
  const STYLE = {
    "Minervini: trend template 8 of 8": [["n8", ">=", 8]], "Minervini: VCP": [["mb", "=", "VCP"]], "Minervini: power play": [["mb", "=", "Power play"]],
    "O'Neil: cup with handle": [["ob", "=", "Cup with handle"]], "O'Neil: double bottom": [["ob", "=", "Double bottom"]], "Stage 2": [["st", "=", "2"]],
  };
  let KEY = "sp_screens", LIQ = null;
  // another market (Korea chart): own saved screens, own money ranges, own volume rule for the scans
  function market(o) { KEY = o.key; LIQ = o.liq || null; Object.assign(F, o.F(P)); }
  const read = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } };
  const write = (o) => { try { localStorage.setItem(KEY, JSON.stringify(o)); return true; } catch (e) { return false; } };
  const mav = (z, id, y) => (id === "c" ? (y ? z.cy : z.c) : z[id + (y ? "y" : "")]);
  function test([k, op, v], x) {
    if (k === "manas") { const f = MF[v]; try { return f ? (!LIQ || LIQ(x)) && !!f(x) : true; } catch (e) { return false; } }
    if (k === "nh" || k === "nl") return !!(x.z && x.z[k] && x.z[k].includes(+v));
    if (k === "ma") {
      const z = x.z; if (!z) return false; const [l, r, p] = v, a = mav(z, l), b = mav(z, r); if (a == null || b == null) return false;
      if (op === "gt") return a > b; if (op === "lt") return a < b;
      if (op === "xa" || op === "xb") { const ay = mav(z, l, 1), by = mav(z, r, 1); if (ay == null || by == null) return false; return op === "xa" ? ay <= by && a > b : ay >= by && a < b; }
      const d = (a / b - 1) * 100, q = +p || 0; return op === "gtp" ? d >= q : op === "ltp" ? d <= -q : Math.abs(d) <= q;
    }
    if (!F[k]) return true;
    const [, get, u] = F[k], a = get(x);
    if (u === null) return Array.isArray(v) ? !v.length || v.includes(a) : a === v;
    if (op === "rng") { const [lo, hi] = v || []; if (a == null) return false; return (lo === "" || lo == null || a >= lo) && (hi === "" || hi == null || a <= hi); }
    if (a == null || v === "" || !isFinite(v)) return v === "";
    return op === ">=" ? a >= v : a <= v;
  }
  const ok = (R, x) => (R || []).every((r) => test(r, x));

  // ---- labels
  const fmt = (n, u) => { if (n === "" || n == null) return "…"; const s = u === "shares" ? (Math.abs(n) >= 1e6 ? +(n / 1e6).toFixed(2) + " M" : Math.abs(n) >= 1e3 ? +(n / 1e3).toFixed(1) + " K" : n) : n; return s + (u === "%" ? "%" : u === "×" ? "×" : ""); };
  function title(r) { const k = r[0]; if (SP[k]) return SP[k][0]; if (k === "ma") return "Moving average"; return F[k] ? F[k][0] : k; }
  function value(r) {
    const [k, op, v] = r;
    if (k === "manas") return v; if (k === "nh" || k === "nl") return (HLO.find((h) => h[0] === +v) || [0, v])[1];
    if (k === "ma") { const [l, rr, p] = v; const c = CMP.find((q) => q[0] === op)[1]; return MAN[l] + " " + c.toLowerCase() + (["gtp", "ltp", "near"].includes(op) ? " " + (p || 0) + "% of" : "") + " " + MAN[rr]; }
    const d = F[k]; if (!d) return ""; const u = d[2];
    if (u === null) { const arr = Array.isArray(v) ? v : [v]; const nm = (a) => ((d[3].find((q) => q[0] === a) || [a, a])[1]); return arr.length > 2 ? arr.length + " picked" : arr.map(nm).join(", "); }
    if (op === "rng") return fmt(v[0], u) + " to " + fmt(v[1], u);
    return (op === ">=" ? "≥ " : "≤ ") + fmt(v, u);
  }
  // ---- groups for the screen menu: [group, [[id, name, rules]]]
  function groups() {
    const my = read();
    // only your own saved screens (Sagar: no ready-made screens; build any search with the + filters, like a new TradingView screen)
    return [["My screens", Object.entries(my).map(([n, r]) => ["u:" + n, n, r])]];
  }
  const rulesOf = (id) => { for (const [, L] of groups()) for (const [i, , r] of L) if (i === id) return r.map((q) => JSON.parse(JSON.stringify(q))); return null; };
  const nameOf = (id) => { for (const [, L] of groups()) for (const [i, n] of L) if (i === id) return n; return "New screen"; };

  // ---- merge data: styles.json rows + stocks.json fields (for Manas scans) + screen.json (z)
  function load(base) {
    base = base || "data/";
    const j = (n) => fetch(base + n, { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    return Promise.all([j("styles.json"), j("stocks.json"), j("screen.json")]).then(([S, K, Q]) => {
      const kk = {}; (K ? K.stocks : []).forEach((x) => (kk[x.s] = x));
      const rows = (S ? S.stocks : K ? K.stocks : []).map((x) => Object.assign({}, kk[x.s] || {}, x, { z: Q && Q.stocks[x.s] }));
      F.sec[3] = [...new Set(rows.map((x) => x.sec).filter(Boolean))].sort().map((t) => [t, t]);
      return { date: (S || K || {}).date, styles: S, rows };
    });
  }

  // ---- chip bar UI (like TradingView's screener filters)
  const QUICK = ["manas", "c", "chg", "r20", "vx", "rs", "ma", "nh", "sec", "adr"];
  const CATS = ["Sagar scans", "Price & volume", "Performance", "Moving averages", "Highs & lows", "Volatility", "Trend & strength", "Patterns", "Security info"];
  const ITEMS = () => [...Object.entries(SP).map(([k, d]) => [k, d[0], d[1]]), ...Object.entries(F).map(([k, d]) => [k, d[0], d[5]])];
  const h = (t, a, ...c) => { const e = document.createElement(t); for (const k in a || {}) { if (k.startsWith("on")) e.addEventListener(k.slice(2), a[k]); else if (a[k] != null) e.setAttribute(k, a[k]); } c.flat().forEach((x) => x != null && e.append(x.nodeType ? x : String(x))); return e; };
  function defRule(k) {
    if (k === "manas") return ["manas", "=", MANAS[0][0]]; if (k === "nh" || k === "nl") return [k, "=", 20]; if (k === "ma") return ["ma", "gt", ["c", "s50"]];
    const d = F[k]; return d[2] === null ? [k, "in", []] : [k, d[4], d[3]];
  }
  let pop = null;
  const closePop = () => { if (pop) { pop.remove(); pop = null; document.removeEventListener("mousedown", outside, true); } };
  const outside = (e) => { if (pop && !pop.contains(e.target) && !e.target.closest(".sc-chip,.sc-add")) closePop(); };
  function openPop(anchor, build) {
    closePop(); pop = h("div", { class: "sc-pop", role: "dialog" }); build(pop); document.body.append(pop);
    const r = anchor.getBoundingClientRect(), w = pop.offsetWidth; pop.style.left = Math.max(6, Math.min(innerWidth - w - 6, r.left)) + "px";
    const top = r.bottom + 4; pop.style.top = (top + pop.offsetHeight > innerHeight - 6 ? Math.max(6, r.top - pop.offsetHeight - 4) : top) + "px";
    setTimeout(() => document.addEventListener("mousedown", outside, true), 0);
    pop.addEventListener("keydown", (e) => { e.stopPropagation(); if (e.key === "Escape") closePop(); });
  }
  function ui(host, api) {
    // api: get() -> rules, set(rules) (also redraws)
    const set = (R) => { api.set(R); render(); };
    function editor(i, anchor, isNew) {
      const R = api.get(), r = i < R.length ? R[i] : null, k = r[0], put = (nr, close) => { const Q = api.get().slice(); Q[i] = nr; set(Q); if (close) closePop(); else reanchor(); };
      const reanchor = () => { const c = host.querySelectorAll(".sc-chip.on")[i]; if (c && pop) { const b = c.getBoundingClientRect(); pop.style.left = Math.max(6, Math.min(innerWidth - pop.offsetWidth - 6, b.left)) + "px"; } };
      const del = () => { const Q = api.get().slice(); Q.splice(i, 1); set(Q); closePop(); };
      openPop(anchor, (P) => {
        P.append(h("div", { class: "sc-ph" }, h("b", null, title(r)), h("button", { type: "button", class: "sc-del", title: "Remove this filter", onclick: del }, "🗑")));
        const list = (opts, cur, pick) => P.append(h("div", { class: "sc-list" }, opts.map(([v, t, sub]) => h("button", { type: "button", class: "sc-opt" + (cur(v) ? " on" : ""), onclick: () => pick(v) }, h("span", null, t), sub ? h("small", null, sub) : null))));
        if (k === "manas") return list(MANAS.map(([n]) => [n, n]), (v) => v === r[2], (v) => put(["manas", "=", v], true));
        if (k === "nh" || k === "nl") return list(HLO.map(([n, t]) => [n, t, k === "nh" ? "Today's high is the highest in " + t.toLowerCase() : "Today's low is the lowest in " + t.toLowerCase()]), (v) => +v === +r[2], (v) => put([k, "=", v], true));
        if (k === "ma") {
          const [l, rr, p] = r[2]; const sl = (cur, on) => { const s = h("select", { onchange: () => on(s.value) }, MAO.map(([a, b]) => h("option", { value: a }, b))); s.value = cur; return s; };
          const pin = h("input", { type: "number", step: "any", value: p || 5, title: "Percent" });
          const row = h("div", { class: "sc-ma" }, sl(l, (v) => put(["ma", r[1], [v, api.get()[i][2][1], +pin.value]])), h("span", { class: "sc-mu" }, "compared with"), sl(rr, (v) => put(["ma", r[1], [api.get()[i][2][0], v, +pin.value]])));
          P.append(row);
          list(CMP.map(([a, b]) => [a, b, ["gtp", "ltp", "near"].includes(a) ? "Uses the % below" : null]), (v) => v === r[1], (v) => { const c = api.get()[i][2]; put(["ma", v, [c[0], c[1], +pin.value]]); });
          pin.addEventListener("input", () => { const c = api.get()[i]; put(["ma", c[1], [c[2][0], c[2][1], +pin.value]]); });
          P.append(h("div", { class: "sc-man" }, h("span", null, "Percent"), pin, h("span", { class: "sc-mu" }, "%")));
          return;
        }
        const d = F[k];
        if (d[7]) P.append(h("div", { class: "sc-hint" }, d[7]));
        if (d[2] === null) {
          let cur = Array.isArray(r[2]) ? r[2].slice() : r[2] ? [r[2]] : [];
          return P.append(h("div", { class: "sc-list" }, d[3].map(([v, t]) => { const cb = h("input", { type: "checkbox" }); cb.checked = cur.includes(v);
            cb.addEventListener("change", () => { cur = cb.checked ? [...cur, v] : cur.filter((q) => q !== v); put([k, "in", cur]); }); return h("label", { class: "sc-opt sc-cb" }, cb, h("span", null, t)); })));
        }
        if (d[6]) list(d[6].map((q, j) => [j, q[0]]), (j) => JSON.stringify([d[6][j][1], d[6][j][2]]) === JSON.stringify([r[1], r[2]]), (j) => put([k, d[6][j][1], d[6][j][2]], true));
        const op = h("select", null, h("option", { value: ">=" }, "At least"), h("option", { value: "<=" }, "At most"), h("option", { value: "rng" }, "Between"));
        op.value = r[1]; const a = h("input", { type: "number", step: "any" }), b = h("input", { type: "number", step: "any" });
        const showB = () => (b.style.display = op.value === "rng" ? "" : "none");
        if (r[1] === "rng") { a.value = r[2][0]; b.value = r[2][1]; } else a.value = r[2];
        const apply = () => { const av = a.value === "" ? "" : +a.value, bv = b.value === "" ? "" : +b.value; put([k, op.value, op.value === "rng" ? [av, bv] : av]); };
        op.addEventListener("change", () => { showB(); apply(); }); a.addEventListener("input", apply); b.addEventListener("input", apply); showB();
        P.append(h("div", { class: "sc-mh" }, "Manual setup"), h("div", { class: "sc-man" }, op, a, b, h("span", { class: "sc-mu" }, d[2])));
        if (isNew) setTimeout(() => a.focus(), 0);
      });
    }
    function picker(anchor) {
      openPop(anchor, (P) => {
        const q = h("input", { type: "search", class: "sc-q", placeholder: "Search filters" }), body = h("div", { class: "sc-list sc-pick" });
        const add = (k) => { const Q = api.get().slice(); Q.push(defRule(k)); set(Q); const chips = host.querySelectorAll(".sc-chip.on"); editor(Q.length - 1, chips[chips.length - 1], true); };
        const show = () => {
          const t = q.value.trim().toLowerCase(); body.textContent = "";
          if (t) ITEMS().filter(([, n, c]) => (n + " " + c).toLowerCase().includes(t)).forEach(([k, n, c]) => body.append(h("button", { type: "button", class: "sc-opt", onclick: () => add(k) }, h("span", null, n), h("small", null, c))));
          else CATS.forEach((c) => { const n = ITEMS().filter((x) => x[2] === c); body.append(h("button", { type: "button", class: "sc-opt sc-cat", onclick: () => { body.textContent = ""; body.append(h("button", { type: "button", class: "sc-opt sc-back", onclick: show }, "‹ " + c)); n.forEach(([k, nm]) => body.append(h("button", { type: "button", class: "sc-opt", onclick: () => add(k) }, h("span", null, nm)))); } }, h("span", null, c), h("small", null, n.length))); });
        };
        q.addEventListener("input", show); P.append(h("div", { class: "sc-ph" }, h("b", null, "Filters")), q, body); show(); setTimeout(() => q.focus(), 0);
      });
    }
    function render() {
      const R = api.get(); host.textContent = ""; host.classList.add("sc-bar");
      R.forEach((r, i) => host.append(h("span", { class: "sc-chip on" }, h("button", { type: "button", class: "sc-cl", onclick: (e) => editor(i, e.currentTarget.parentNode) }, h("span", { class: "sc-t" }, title(r)), " ", h("b", null, value(r))),
        h("button", { type: "button", class: "sc-x", title: "Remove", onclick: () => { const Q = api.get().slice(); Q.splice(i, 1); set(Q); closePop(); } }, "×"))));
      const used = new Set(R.map((r) => r[0]));
      QUICK.filter((k) => !used.has(k)).forEach((k) => host.append(h("span", { class: "sc-chip" }, h("button", { type: "button", class: "sc-cl", onclick: (e) => { const Q = api.get().slice(); Q.push(defRule(k)); set(Q); const c = host.querySelectorAll(".sc-chip.on"); editor(Q.length - 1, c[c.length - 1], true); } }, (SP[k] || F[k])[0], " ▾"))));
      host.append(h("button", { type: "button", class: "sc-add", title: "Add a filter", onclick: (e) => picker(e.currentTarget) }, "+"));
    }
    render();
    return { render, close: closePop };
  }
  // ---- styles for the chips and pop-ups (shared, theme colours from the page's CSS variables)
  const css = `.sc-bar{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.sc-chip{display:inline-flex;align-items:center;border:1px solid var(--border,#e0e3eb);border-radius:6px;background:transparent;font-size:13px;line-height:1;max-width:100%}
.sc-chip .sc-cl{border:0;background:none;color:inherit;font:inherit;padding:6px 9px;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:320px}
.sc-chip:hover{background:var(--surface-2,rgba(128,128,128,.1))}
.sc-chip.on{background:var(--text-primary,#131722);border-color:var(--text-primary,#131722);color:var(--surface-1,#fff)}
.sc-chip.on .sc-t{opacity:.75}.sc-chip.on b{font-weight:600}
.sc-x{border:0;background:none;color:inherit;font-size:15px;padding:0 8px 0 2px;cursor:pointer;opacity:.7}.sc-x:hover{opacity:1}
.sc-add{width:30px;height:30px;border:1px solid var(--border,#e0e3eb);border-radius:6px;background:transparent;color:inherit;font-size:18px;cursor:pointer}
.sc-add:hover{background:var(--surface-2,rgba(128,128,128,.1))}
.sc-hint{padding:6px 12px 8px;font-size:12px;line-height:1.35;color:var(--text-muted,#787b86);border-bottom:1px solid var(--border,#e0e3eb)}
.sc-pop{position:fixed;z-index:90;width:300px;max-height:min(460px,80vh);display:flex;flex-direction:column;background:var(--surface-1,#fff);color:var(--text-primary,#131722);border:1px solid var(--border,#e0e3eb);border-radius:8px;box-shadow:0 6px 24px rgba(0,0,0,.18);padding:8px;font-size:13px}
.sc-ph{display:flex;align-items:center;justify-content:space-between;padding:2px 4px 6px}.sc-ph b{font-size:14px}
.sc-del{border:0;background:none;cursor:pointer;font-size:14px;opacity:.6}.sc-del:hover{opacity:1}
.sc-list{overflow:auto;display:flex;flex-direction:column;min-height:0;flex:1 1 auto}
.sc-opt{display:flex;flex-direction:column;align-items:flex-start;text-align:left;border:0;background:none;color:inherit;font:inherit;padding:6px 8px;border-radius:4px;cursor:pointer}
.sc-opt small{color:var(--text-muted,#787b86);font-size:11px;margin-top:2px}.sc-opt:hover{background:var(--surface-2,rgba(128,128,128,.1))}.sc-opt.on{background:rgba(41,98,255,.12);color:#2962ff}
.sc-cat,.sc-pick .sc-opt{flex-direction:row;justify-content:space-between;align-items:center}.sc-back{font-weight:600}
.sc-cb{flex-direction:row;gap:8px;align-items:center}
.sc-mh{font-size:11px;text-transform:uppercase;letter-spacing:.04em;color:var(--text-muted,#787b86);margin:8px 4px 4px;border-top:1px solid var(--border,#e0e3eb);padding-top:8px}
.sc-man,.sc-ma{display:flex;gap:6px;align-items:center;padding:2px 4px}.sc-ma{flex-wrap:wrap;padding-bottom:6px}
.sc-man select,.sc-man input,.sc-ma select,.sc-q{font:inherit;font-size:13px;padding:5px 6px;border:1px solid var(--border,#e0e3eb);border-radius:4px;background:var(--surface-1,#fff);color:inherit;min-width:0}
.sc-man input{width:72px}.sc-mu{color:var(--text-muted,#787b86);font-size:12px}.sc-q{margin:0 0 6px;width:100%;box-sizing:border-box}`;
  if (typeof document !== "undefined") document.head.append(Object.assign(document.createElement("style"), { textContent: css }));
  window.SCR = { F, READY, STYLE, MANAS, MAO, market, read, write, ok, test, title, value, groups, rulesOf, nameOf, load, ui };
})();
