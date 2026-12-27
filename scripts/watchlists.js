// Running watchlists, one per scan, for the Lists page (lists.html).
// Rule (Sagar, 21 Dec 2026): add each market day's scan stocks, never remove any.
// Reads the SCANS array in scan.html, so a new or renamed scan is picked up on its own.
// Usage: node scripts/watchlists.js   (after update.py; writes data/watchlists.json)
"use strict";
const fs = require("fs"), path = require("path");
const ROOT = path.join(__dirname, "..");
const read = (f) => fs.readFileSync(path.join(ROOT, f), "utf8");
const OUT = path.join(ROOT, "data/watchlists.json");

const START = "2026-11-25"; // the lists begin with the 20 market days up to 22 Dec 2026
const SKIP = new Set(["n52", "ms"]); // dropped by Sagar: within 5% of 52-week high; MACD sell is not a buy list
const NAMES = { h1m: "1M High", h3m: "3M High", h6m: "6M High", h52: "52W High", u20: "Up 20% in 1M", u30: "Up 30% in 3M", u100: "Up 100% in 1Y",
  rs80: "RS 80+", rsm: "RS 20MA", rsl: "RS Line", ipo: "IPO 6M", rbull: "Raging Bulls", mb0: "MACD Buy" };

const source = read("scan.html").match(/const SCANS = (\[[\s\S]*?\n\s*\]);/);
if (!source) throw new Error("SCANS array not found in scan.html");
const scans = eval(source[1]).filter((s) => !SKIP.has(s.id));

const latest = JSON.parse(read("data/stocks.json"));
const saved = JSON.parse(read("data/scans/index.json")).dates;
const old = fs.existsSync(OUT) ? JSON.parse(fs.readFileSync(OUT, "utf8")) : { lists: [] };

// Each list is id -> { symbol: [first day in the scan, last day in the scan] }
const lists = scans.map((scan) => {
  const before = old.lists.find((l) => l.id === scan.id);
  return { id: scan.id, name: NAMES[scan.id] || scan.t.split(/[:(]/)[0].trim().slice(0, 25), rule: scan.t, stocks: before ? before.stocks : {}, isNew: !before };
});
const days = [...new Set([...saved, latest.date])].filter((d) => d >= START).sort();
for (const day of days) {
  const todo = lists.filter((l) => l.isNew || !old.date || day >= old.date); // the last saved day is read again in case its data was corrected
  if (!todo.length) continue;
  const stocks = (day === latest.date ? latest : JSON.parse(read(`data/scans/${day}.json`))).stocks;
  for (const list of todo) {
    const { f } = scans.find((s) => s.id === list.id);
    for (const x of stocks) {
      if (!f(x)) continue;
      const seen = list.stocks[x.s];
      list.stocks[x.s] = [seen ? seen[0] : day, day];
    }
  }
}
lists.forEach((l) => { delete l.isNew; });
fs.writeFileSync(OUT, JSON.stringify({ date: latest.date, from: START, lists }));
console.log(`watchlists.json: ${latest.date}, ` + lists.map((l) => `${l.name} ${Object.keys(l.stocks).length}`).join(", "));
