/* SIP maths, shared by sip.html (in the browser) and scripts/sip.js (the daily ranking tables).
   A series is {t: [dates], p: [prices adjusted for bonus and right shares], f: [adjustment factor], div: [[book close, net cash per share]]}.
   Real price on a day = p / f. */
(function (root, make) { if (typeof module === "object" && module.exports) module.exports = make(); else root.SIP = make(); })(typeof self !== "undefined" ? self : this, function () {
  "use strict";
  const DIV_TAX = 0.05; // final tax on dividends, bonus shares included
  const LOOKBACK = 21;  // market days in "one month" for dip buying

  // broker commission (minimum Rs 10) + SEBON fee on a buy; same rates as the Journal page
  function buyFee(v) {
    const r = v <= 5e4 ? 0.0036 : v <= 5e5 ? 0.0033 : v <= 2e6 ? 0.0031 : v <= 1e7 ? 0.0027 : 0.0024;
    return Math.max(10, v * r) + v * 0.00015;
  }
  const pctFee = (v) => v * 0.00375; // the ranking tables: same rate for all, no Rs 10 minimum

  /* rows of events.json or funds.json -> net cash per share. face = Rs 100 for shares, Rs 10 for fund units */
  function dividends(rows, face) {
    return (rows || []).filter((r) => r[1] === "D" && r[0]).map((r) => [r[0], Math.max(0, (+r[3] || 0) - DIV_TAX * ((+r[2] || 0) + (+r[3] || 0))) / 100 * face])
      .filter((r) => r[1] > 0).sort((a, b) => (a[0] < b[0] ? -1 : 1));
  }

  // the same day k months later; the 31st becomes the 30th or 28th in short months
  function addMonths(iso, k) {
    const y = +iso.slice(0, 4), m = +iso.slice(5, 7) - 1 + k, d = +iso.slice(8, 10);
    const last = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
    return new Date(Date.UTC(y, m, Math.min(d, last))).toISOString().slice(0, 10);
  }

  // first position in the sorted list t that is on or after day d
  function at(t, d) { let lo = 0, hi = t.length; while (lo < hi) { const m = (lo + hi) >> 1; if (t[m] < d) lo = m + 1; else hi = m; } return lo; }

  /* Yearly return of dated payments (XIRR). flows: [[date, amount]], money in is negative. */
  function xirr(flows) {
    if (flows.length < 2) return null;
    const t0 = Date.parse(flows[0][0]), F = flows.map(([d, a]) => [(Date.parse(d) - t0) / 864e5 / 365, a]);
    const npv = (r) => F.reduce((s, [y, a]) => s + a * Math.pow(1 + r, -y), 0);
    let lo = -0.9999, hi = 10;
    if (!(npv(lo) > 0 && npv(hi) < 0)) return null;
    for (let i = 0; i < 80; i++) { const m = (lo + hi) / 2; if (npv(m) > 0) lo = m; else hi = m; }
    return (lo + hi) / 2;
  }

  /* o: {amount, every: months, from, to, step: % more each year, dip: buy only after this % fall in a month,
         whole: whole shares only, fee: value -> rupees, cash: count cash dividends, take: sell this % of it once a year,
         track: keep the daily line [day, worth, put in, taken out, fall from the top %, average cost]} */
  function run(S, o) {
    const n = S.t.length, a = at(S.t, o.from), z = o.to ? at(S.t, o.to + "~") - 1 : n - 1;
    if (a >= n || z < a) return null;
    const start = S.t[a] > addMonths(o.from, 1) ? S.t[a] : o.from; // listed later: begin on its first day
    const fee = o.fee || (() => 0), div = o.cash === false ? [] : S.div || [];
    let units = 0, wait = 0, put = 0, count = 0, buys = 0, spent = 0, got = 0, fees = 0, low = 0, lowDay = "", taken = 0, years1 = 1, held = 1, top = 1, fall = 0, fallDay = "", k = 0, due = addMonths(start, 0), v = 0;
    let j = div.findIndex((x) => x[0] > S.t[a]); if (j < 0) j = div.length;
    const flows = [], line = [], buysAt = [];
    for (let i = a; i <= z; i++) {
      const day = S.t[i], p = S.p[i], f = S.f ? S.f[i] : 1, before = v, put0 = put;
      // cash dividends go into the next buy. Shares held the day before book closure count.
      while (j < div.length && div[j][0] <= day) { const c = i > a ? units * S.f[i - 1] * div[j][1] : 0; wait += c; got += c; j++; }
      let turn = false;
      while (due <= day && (i < z || i === a)) { // a payment on the very last day would only dilute the result
        const amt = o.amount * Math.pow(1 + (o.step || 0) / 100, Math.floor(k * o.every / 12));
        flows.push([day, -amt]); put += amt; wait += amt; count++; k++; due = addMonths(start, k * o.every); turn = true;
      }
      if (turn && (!o.dip || (i >= LOOKBACK && p <= S.p[i - LOOKBACK] * (1 - o.dip / 100)))) {
        const real = p / f; let q = wait / real;
        const cost = (x) => x * real + fee(x * real);
        if (o.whole) { q = Math.floor(q); while (q > 0 && cost(q) > wait + 1e-9) q--; }
        else for (let r = 0; r < 4; r++) q = Math.max(0, wait - fee(q * real)) / real;
        if (q > 0) { const c = o.whole ? cost(q) : wait; fees += c - q * real; spent += c; wait -= c; units += q / f; buys++; if (o.track) buysAt.push([day, real, q]); }
      }
      v = units * p + wait;
      // growth without the new money, to measure the fall from the top
      if (before > 0) held *= Math.max(0, v - (put - put0)) / before;
      if (held > top) top = held; if (held / top - 1 < fall) { fall = held / top - 1; fallDay = day; }
      if (o.take && i < z && day >= addMonths(start, 12 * years1)) { // money taken out once a year
        const real = p / f; let q = units * f * o.take / 100; if (o.whole) q = Math.floor(q);
        const c = q > 0 ? q * real - fee(q * real) : 0;
        if (c > 0) { spent *= 1 - q / f / units; units -= q / f; taken += c; fees += q * real - c; flows.push([day, c]); v = units * p + wait; }
        while (addMonths(start, 12 * years1) <= day) years1++;
      }
      if (count >= 3 && (v + taken) / put - 1 < low) { low = (v + taken) / put - 1; lowDay = day; }
      if (o.track) line.push([day, v, put, taken, held / top - 1, units > 0 ? spent / units : null]);
    }
    const end = S.t[z], years = (Date.parse(end) - Date.parse(S.t[a])) / 864e5 / 365;
    const x = years >= 0.98 ? xirr(flows.concat([[end, v]])) : null; // a yearly figure needs about a year
    return { from: S.t[a], to: end, years, count, buys, put, value: v, gain: (v + taken) / put - 1, xirr: x, low, lowDay, taken, fall, fallDay, units: units * (S.f ? S.f[z] : 1), wait, got, fees, avg: units ? spent / units : null, last: S.p[z], line, buysAt, flows };
  }

  /* The same SIP begun in every month there is data for: [{from, xirr, gain}] */
  function rolling(S, o, years) {
    const out = [], end = S.t[S.t.length - 1];
    for (let d = S.t[0]; ; d = addMonths(d, 1)) {
      const to = addMonths(d, years * 12); if (to > end) break;
      const r = run(S, { ...o, from: d, to, track: false }); if (r && r.xirr != null && r.from <= addMonths(d, 1)) out.push({ from: d, to, xirr: r.xirr, gain: r.gain });
    }
    return out;
  }
  /* One amount put in on the first day, dividends put back in: [[date, value starting at 1]] */
  function total(S) {
    const out = [], div = S.div || []; let v = 1, j = 0;
    while (j < div.length && div[j][0] <= S.t[0]) j++;
    for (let i = 0; i < S.t.length; i++) {
      if (i) { let c = 0; while (j < div.length && div[j][0] <= S.t[i]) c += div[j++][1] * (S.f ? S.f[i - 1] : 1); v *= (S.p[i] + c) / S.p[i - 1]; }
      out.push([S.t[i], v]);
    }
    return out;
  }
  /* last value of each month, by year: {2026: [12 values or null]} of fn(line row) */
  function months(line, fn) {
    const out = {}; line.forEach((x) => { const y = x[0].slice(0, 4); (out[y] = out[y] || Array(12).fill(null))[+x[0].slice(5, 7) - 1] = fn(x); }); return out;
  }
  const middle = (l) => { if (!l.length) return null; const s = [...l].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };

  /* Planning ahead: yearly return r (%), step-up (%), monthly payments made at the start of each month */
  function plan(amount, r, years, step) {
    const m = Math.pow(1 + r / 100, 1 / 12) - 1, rows = []; let v = 0, put = 0;
    for (let y = 0; y < years; y++) { const a = amount * Math.pow(1 + (step || 0) / 100, y); for (let i = 0; i < 12; i++) { put += a; v = (v + a) * (1 + m); } rows.push({ y: y + 1, a, put, v }); }
    return { put, value: v, rows };
  }

  return { buyFee, pctFee, dividends, addMonths, at, xirr, run, rolling, total, months, middle, plan };
});
