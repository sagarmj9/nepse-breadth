// SIP results for every stock and open-ended fund, shown on sip.html. Writes data/sip.json.
// Run after update.py, events.py and funds.py: node scripts/sip.js
// Table rules: Rs 1,000 a month, part shares allowed so that a Rs 200 and a Rs 40,000 stock compare fairly,
// broker commission on stock buys, cash dividends (after 5% tax) put into the next buy.
"use strict";
const fs = require("fs"), path = require("path"), SIP = require("../styles/sip.js");
const DATA = path.join(__dirname, "../data");
const json = (f, none) => { try { return JSON.parse(fs.readFileSync(path.join(DATA, f), "utf8")); } catch (e) { if (none !== undefined && e.code === "ENOENT") return none; throw e; } };
const lines = (f) => fs.readFileSync(path.join(DATA, f), "utf8").trim().split("\n").slice(1).map((l) => l.split(","));
const YEARS = [1, 3, 5], ROLL = 3; // a period is left out when the stock was not listed for all of it

const adj = json("adj.json"), ev = json("events.json").ev;
const recent = {};
lines("prices.csv").forEach((p) => { const m = (recent[p[1]] = recent[p[1]] || new Map()), old = m.get(p[0]); if (!old || +p[7] > old[1]) m.set(p[0], [+p[5], +p[7] || 0]); });

function stock(s) {
  const m = new Map(json("chart/" + s + ".json", []).map((b) => [b[0], b[4]]));
  (recent[s] || new Map()).forEach((x, d) => m.set(d, x[0]));
  const t = [...m.keys()].filter((d) => m.get(d) > 0).sort(), f = t.map((d) => (adj[s] || []).reduce((k, e) => (d < e[0] ? k * e[1] : k), 1));
  return { t, f, p: t.map((d, i) => m.get(d) * f[i]), div: SIP.dividends(ev[s], 100) };
}
const flat = (pairs, div) => ({ t: pairs.map((x) => x[0]), p: pairs.map((x) => x[1]), f: pairs.map(() => 1), div: div || [] });

function index() {
  const m = new Map(json("chart/_NEPSE.json")); lines("nepse_index.csv").forEach((p) => +p[1] > 0 && m.set(p[0], +p[1]));
  return flat([...m].sort((a, b) => (a[0] < b[0] ? -1 : 1)));
}

const r4 = (x) => (x == null ? null : Math.round(x * 1e4) / 1e4);
function results(S, fee, asof) {
  if (!S.t.length) return null;
  const o = { amount: 1000, every: 1, fee }, out = { from: S.t[0] };
  YEARS.forEach((y) => { const from = SIP.addMonths(asof, -12 * y);
    const r = SIP.run(S, { ...o, from }); if (r && r.from <= SIP.addMonths(from, 1)) out[y] = [r.put, Math.round(r.value), r4(r.gain), r4(r.xirr), r4(r.low)]; });
  const roll = SIP.rolling(S, o, ROLL).map((x) => x.xirr);
  if (roll.length >= 6) out.roll = [roll.length, roll.filter((x) => x > 0).length, r4(Math.min(...roll)), r4(SIP.middle(roll)), r4(Math.max(...roll))];
  return out;
}

const uni = lines("universe.csv").map((p) => p[0]), nepse = index(), asof = nepse.t[nepse.t.length - 1];
// The index line goes along because GitHub Pages does not serve chart/_NEPSE.json (files that begin with _).
const out = { asof, roll: ROLL, index: nepse.t.map((d, i) => [d, nepse.p[i]]), nepse: results(nepse, null, asof), stocks: {}, funds: {} };
uni.forEach((s) => { const r = results(stock(s), SIP.pctFee, asof); if (r) out.stocks[s] = r; });
Object.entries(json("funds.json", { funds: {} }).funds).forEach(([s, f]) => {
  if (!f.nav.length) return;
  const S = flat(f.nav, SIP.dividends(f.div, 10)), r = results(S, null, asof);
  // all-time and one-year change of a one-time investment, dividends put back in
  const once = (from) => { const x = SIP.run(S, { amount: 1000, every: 1200, from }); return x && [r4(x.gain), r4(x.xirr)]; };
  out.funds[s] = { ...r, n: f.n, size: f.size, nav: f.nav[f.nav.length - 1], all: once(S.t[0]), y1: r[1] ? once(SIP.addMonths(asof, -12)) : null };
});
if (Object.keys(out.stocks).length < 100) throw new Error("Too few stocks, nothing saved");
fs.writeFileSync(path.join(DATA, "sip.json"), JSON.stringify(out));
console.log("sip.json:", Object.keys(out.stocks).length, "stocks,", Object.keys(out.funds).length, "funds, NEPSE", JSON.stringify(out.nepse));
