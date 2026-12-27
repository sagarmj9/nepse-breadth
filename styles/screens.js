/* Shared screener rules: used by screener.html and the Screener panel on chart.html, so both always give the same stocks. */
(function () {
  const ret = (n) => (x) => (x.ret ? x.ret[n] : null), ma = (n) => (x) => (x.ma ? x.ma[n] : null);
  // number fields: [name, value, unit, starting value, starting direction]; list fields: [name, value, null, choices]
  const F = {
    c: ["Price", (x) => x.c, "Rs", 200, ">="], chg: ["Change today", (x) => x.chg, "%", 3, ">="], r5: ["Change, 1 week", ret("5"), "%", 5, ">="], r20: ["Change, 1 month", ret("20"), "%", 10, ">="], r60: ["Change, 3 months", ret("60"), "%", 20, ">="], r125: ["Change, 6 months", ret("125"), "%", 30, ">="], r250: ["Change, 1 year", ret("250"), "%", 50, ">="],
    rs: ["RS rating", (x) => x.rs, "", 80, ">="], sr: ["Sector rank (1 = strongest)", (x) => x.sr, "", 4, "<="], fh: ["From 52-week high", (x) => x.fh, "%", -15, ">="], fl: ["Above 52-week low", (x) => x.fl, "%", 30, ">="],
    m10: ["From 10-day average", ma("10"), "%", 0, ">="], m20: ["From 20-day average", ma("20"), "%", 0, ">="], m50: ["From 50-day average", ma("50"), "%", 0, ">="], m150: ["From 150-day average", ma("150"), "%", 0, ">="], m200: ["From 200-day average", ma("200"), "%", 0, ">="],
    adr: ["ADR (average daily range)", (x) => x.adr, "%", 3, ">="], tight: ["5-day closing range", (x) => x.tight, "%", 3, "<="], vx: ["Volume today vs average", (x) => x.vx, "×", 1.5, ">="], ud: ["Up/down volume, 50 days", (x) => x.ud, "×", 1.2, ">="], to: ["Turnover today", (x) => (x.to == null ? null : x.to / 1e5), "lakh", 100, ">="],
    n8: ["Minervini checks", (x) => (x.tt ? x.tt.reduce((a, b) => a + b, 0) : null), "of 8", 7, ">="], stw: ["Weeks in this stage", (x) => (x.st ? x.st.wk : null), "", 6, "<="], mrs: ["Relative strength to NEPSE", (x) => (x.st ? x.st.rs : null), "%", 0, ">="], days: ["Trading days since listing", (x) => x.days, "", 125, "<="],
    st: ["Stage", (x) => (x.st ? String(x.st.s) : ""), null, [["1", "1, bottoming"], ["2", "2, rising"], ["3", "3, topping"], ["4", "4, falling"]]],
    mb: ["Minervini base", (x) => (x.mb ? x.mb.type : ""), null, ["VCP", "Flat base", "Power play"].map((t) => [t, t])], ob: ["O'Neil base", (x) => (x.ob ? x.ob.type : ""), null, ["Cup with handle", "Double bottom", "Flat base"].map((t) => [t, t])],
    cdl: ["Candle today", (x) => x.cdl || "", null, ["Bullish engulfing", "Hammer", "Inverted hammer", "Full-body up", "Inside day", "Doji", "Bearish engulfing", "Shooting star", "Hanging man", "Full-body down"].map((t) => [t, t])],
  };
  const READY = {
    "Strong and quiet": [["rs", ">=", 80], ["m50", ">=", 0], ["tight", "<=", 3], ["fh", ">=", -15]], "Pullback in an uptrend": [["st", "=", "2"], ["m20", "<=", 0], ["m50", ">=", 0]], "High volume push": [["chg", ">=", 3], ["vx", ">=", 2]],
    "Fast movers": [["adr", ">=", 4], ["r20", ">=", 15]], "Leader in a strong sector": [["rs", ">=", 80], ["sr", "<=", 3], ["fh", ">=", -10]], "Young stocks": [["days", "<=", 250], ["m20", ">=", 0]], "New stage 2": [["st", "=", "2"], ["stw", "<=", 6]],
  };
  // other styles, kept under their own names (not Manas)
  const STYLE = {
    "Minervini: trend template 8 of 8": [["n8", ">=", 8]], "Minervini: VCP": [["mb", "=", "VCP"]], "Minervini: power play": [["mb", "=", "Power play"]],
    "O'Neil: cup with handle": [["ob", "=", "Cup with handle"]], "O'Neil: double bottom": [["ob", "=", "Double bottom"]], "Stage 2": [["st", "=", "2"]],
  };
  // Sagar's Manas scans: same tests as scan.html (needs the stocks.json fields hi, a50, a200, fromHigh, rsm, rsl)
  const MANAS = [
    ["New 1-month high", (x) => x.hi.includes(20) && x.a50 === true && x.a200 === true], ["New 3-month high", (x) => x.hi.includes(60) && x.a50 === true && x.a200 === true],
    ["New 6-month high", (x) => x.hi.includes(120) && x.a50 === true && x.a200 === true], ["New 52-week high", (x) => x.hi.includes(250)],
    ["Up 20%+ in 1 month", (x) => x.ret["20"] != null && x.ret["20"] >= 20], ["Up 30%+ in 3 months", (x) => x.ret["60"] != null && x.ret["60"] >= 30], ["Up 100%+ in 1 year", (x) => x.ret["250"] != null && x.ret["250"] >= 100],
    ["RS rating 80+", (x) => x.rs != null && x.rs >= 80], ["RS 20MA", (x) => x.rsm === true], ["RS Line", (x) => x.rsl === true],
    ["IPO, last 6 months", (x) => x.days != null && x.days <= 125], ["Raging Bulls", (x) => x.chg != null && x.chg >= 3 && x.vx != null && x.vx >= 3],
  ];
  const KEY = "sp_screens";
  const read = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } };
  const write = (o) => { try { localStorage.setItem(KEY, JSON.stringify(o)); return true; } catch (e) { return false; } };
  // does stock x pass every rule in R?
  const ok = (R, x) => R.every(([k, op, v]) => { if (!F[k]) return true; const [, get, u] = F[k], a = get(x); if (u === null) return a === v; if (a == null || v === "" || !isFinite(v)) return v === ""; return op === ">=" ? a >= v : a <= v; });
  window.SCR = { F, READY, STYLE, MANAS, KEY, read, write, ok };
})();
