"""
Company size (market value) and number of trades per stock, from NEPSE's own price list.

Runs after update.py in the daily job, for the latest day in data/prices.csv. Writes:
  data/marketcap.json   {date, cap: {symbol: market value in rupees}, trades: {symbol: trades that day}}
A stock that did not trade that day keeps its last known market value. Used by the Overview page (index.html).
"""
import csv
import json
import os

from sector_index import with_retry

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
OUT = os.path.join(DATA, "marketcap.json")


def rows(name):
    with open(os.path.join(DATA, name), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    from nepse import Nepse
    universe = {r["symbol"] for r in rows("universe.csv")}
    days = sorted({r["date"] for r in rows("prices.csv")}, reverse=True)
    old = {}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            old = json.load(f)
    n = Nepse()
    n.setTLSVerification(False)  # NEPSE's SSL certificate issue (library guidance), same as update.py

    def day(d):
        res = with_retry(n.getPriceVolumeHistory, d)
        return [r for r in (res.get("content", []) if isinstance(res, dict) else res or []) if r["symbol"] in universe]

    unit = 1e6     # NEPSE gives the market value in million rupees
    cap = {s: v for s, v in old.get("cap", {}).items() if s in universe}
    today = day(days[0])
    if not today:
        raise SystemExit(f"no price list for {days[0]}, nothing saved")
    got = {r["symbol"]: r["marketCapitalization"] * unit for r in today if r.get("marketCapitalization")}
    cap.update(got)
    for d in days[1:10]:           # first run: stocks that did not trade on the latest day
        if len(cap) >= len(universe) or old:
            break
        for r in day(d):
            if r.get("marketCapitalization"):
                cap.setdefault(r["symbol"], r["marketCapitalization"] * unit)
    if not got:
        raise SystemExit(f"no market values in the price list; fields: {sorted(today[0])}")
    trades = {r["symbol"]: r["totalTrades"] for r in today if r.get("totalTrades")}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"date": days[0], "cap": {s: round(cap[s]) for s in sorted(cap)}, "trades": dict(sorted(trades.items()))},
                  f, separators=(",", ":"))
    print(f"marketcap.json: {days[0]}, {len(got)} of {len(universe)} stocks today, {len(cap)} in all")


if __name__ == "__main__":
    main()
