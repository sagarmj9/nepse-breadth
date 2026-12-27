"""
15-minute candles per stock, built from the trade times in NEPSE's floorsheet. Called by brokers.py after the close.

NEPSE only serves the latest day, so the history grows from the first saved day.
  data/intra/days/<date>.json   {"date", "stocks": {symbol: [[slot, open, high, low, close, volume], ...]}}
  data/intra/<symbol>.json      finished months: [[date, slot, open, high, low, close, volume], ...]
  data/intra/index.json         {"first": first day saved, "days": [days that are still separate files]}
Slot 0 is 11:00-11:15 and slot 15 is 14:45-15:00 Nepal time; slots without a trade are left out.
Finished months move into one file per stock, so the chart never has to load many files and the repo stays small.
Trades matched in the pre-open (10:45) belong to the 11:00 candle, as in NEPSE's own open price.
Prices are as traded; the chart applies the bonus and right share factors (data/adj.json).
"""
import csv
import json
import os

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
DIR = os.path.join(DATA, "intra")
DAYS = os.path.join(DIR, "days")
OPEN, SLOT, SLOTS = 11 * 60, 15, 16
LOT = 10   # smaller trades (odd lots) count in the volume but do not move NEPSE's official open, high, low or close


def path(day):
    return os.path.join(DAYS, day + ".json")


def dump(p, obj):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, separators=(",", ":"))


def read(p, default):
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def num(x):
    x = round(x, 2)
    return int(x) if x == int(x) else x


def slot_of(t):
    m = int(t[11:13]) * 60 + int(t[14:16]) - OPEN
    return min(SLOTS - 1, max(0, m // SLOT))


def candles(trades, universe, day):
    """trades: contract id -> (symbol, buyer, seller, shares, rupees, date, rate, time)."""
    by = {}
    for cid, t in sorted(trades.items(), key=lambda kv: (kv[1][7], kv[0])):
        if t[0] in universe and t[5] == day:
            by.setdefault(t[0], []).append(t)
    out = {}
    for sym, L in sorted(by.items()):
        lot = LOT if any(t[3] >= LOT for t in L) else 0
        bars, early = [], 0   # early: odd lots before the first normal trade
        for t in L:
            q, p, k = t[3], t[6], slot_of(t[7])
            if q >= lot:
                if not bars or bars[-1][0] != k:
                    bars.append([k, p, p, p, p, early])
                    early = 0
                b = bars[-1]
                b[2], b[3], b[4] = max(b[2], p), min(b[3], p), p
                b[5] += q
            elif bars:
                bars[-1][5] += q
            else:
                early += q
        out[sym] = [[b[0]] + [num(v) for v in b[1:]] for b in bars]
    return out


def official(day):
    with open(os.path.join(DATA, "prices.csv"), encoding="utf-8") as f:
        return {r["symbol"]: r for r in csv.DictReader(f) if r["date"] == day}


def day_bar(L):
    return [L[0][1], max(b[2] for b in L), min(b[3] for b in L), L[-1][4], sum(b[5] for b in L)]


def check(stocks, day):
    off, bad = official(day), []
    for s, L in stocks.items():
        if s in off:
            want = [float(off[s][k]) for k in ("open", "high", "low", "close", "volume")]
            got = day_bar(L)
            if any(abs(a - b) > 0.051 for a, b in zip(want, got)):
                bad.append((s, want, got))
    print(f"intraday {day}: {len(stocks)} stocks, {len(off)} official, {len(bad)} differ {bad[:10]}")
    return bad


def fold(month):
    """Move the days before this month out of the day files into one file per stock."""
    old = sorted(f[:-5] for f in os.listdir(DAYS) if f.endswith(".json") and f[:7] < month)
    add = {}
    for day in old:
        for s, L in read(path(day), {})["stocks"].items():
            add.setdefault(s, []).extend([day] + b for b in L)
    for s, L in add.items():
        p = os.path.join(DIR, s + ".json")
        dump(p, [b for b in read(p, []) if b[0] not in old] + L)
    for day in old:
        os.remove(path(day))


def save(trades, universe, day):
    os.makedirs(DAYS, exist_ok=True)
    out_of_hours = sum(not "10:30" <= t[7][11:16] < "15:00" for t in trades.values())
    if out_of_hours:
        print(f"::warning::{out_of_hours} trades outside 10:30-15:00, check the market hours in intraday.py")
    stocks = candles(trades, universe, day)
    if check(stocks, day):
        print("::warning::some candles differ from the official day prices")
    fold(day[:7])
    dump(path(day), {"date": day, "stocks": stocks})
    index = os.path.join(DIR, "index.json")
    first = min(day, read(index, {}).get("first") or day)
    dump(index, {"first": first, "days": sorted(f[:-5] for f in os.listdir(DAYS) if f.endswith(".json"))})
