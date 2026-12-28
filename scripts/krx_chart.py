"""
Files for the Korea Chart page (kr/chart.html) and its Screener panel. Runs after krx_update.py.

The browser can't load the 90 MB of monthly price files, so the same prices are saved per stock:
  data/kr/chart/CODE.json   one stock, 2019 up to the end of an older month (rewritten about once a month,
                            so the daily commit stays small)
  data/kr/recent.json       the market days, and every stock's bars after that month
  data/kr/styles.json       screener fields, same code as NEPSE (styles.py)
  data/kr/screen.json       screener fields, same code as NEPSE (screen.py)

Bars of one stock: {"s": first day, "x": [days it did not trade], "o": [...], "h", "l", "c", "v"}; days are positions in
recent.json "days". Prices are adjusted for splits and bonus issues; days without any trade (halts) are left out.
"""
import csv
import glob
import json
import os
from bisect import bisect_left
from collections import defaultdict
from datetime import date, timedelta

import screen
import styles
from styles import O, H, L, C, V

KR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "kr")
CHART = os.path.join(KR, "chart")
REFRESH_DAYS = 15       # krx_update.py downloads the last 14 days again, so those must stay out of the history files
MIN_SECTOR = 3          # KRX has 100+ industries; only those with at least 3 tracked stocks get a rank


def load_prices(universe):
    """symbol -> (dates, bars [o, h, l, c, v]), adjusted, days without trades left out."""
    raw = defaultdict(list)
    for p in sorted(glob.glob(os.path.join(KR, "prices", "*.csv"))):
        with open(p, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["symbol"] in universe:
                    raw[r["symbol"]].append((r["date"], int(r["open"]), int(r["high"]), int(r["low"]), int(r["close"]),
                                             float(r["prev_close"] or 0), int(r["volume"])))
    out = {}
    for s, rs in raw.items():
        rs.sort()
        ds, bars, last = [], [], None
        for d, o, h, l, c, prev, v in rs:
            # same rule as update.py: a lowered (or raised) "previous close" means a split or bonus issue
            if last and prev and abs(prev / last - 1) > 0.01:
                f = prev / last
                for b in bars:
                    for k in (O, H, L, C):
                        b[k] *= f
                    b[V] /= f
            last = c
            if v > 0:
                ds.append(d)
                bars.append([o, max(o, h, l, c), min(o, h, l, c), c, v])
        if ds:
            out[s] = (ds, [[round(x) for x in b] for b in bars])
    return out


def pack(ds, bars, pos):
    """One stock's bars as columns."""
    at = [pos[d] for d in ds]
    have = set(at)
    return {"s": at[0], "x": [i for i in range(at[0], at[-1]) if i not in have],
            **{name: [b[k] for b in bars] for k, name in ((O, "o"), (H, "h"), (L, "l"), (C, "c"), (V, "v"))}}


def save(path, obj):
    """Write only when something changed."""
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    try:
        with open(path, encoding="utf-8") as f:
            if f.read() == text:
                return 0
    except OSError:
        pass
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return 1


def main():
    with open(os.path.join(KR, "universe.csv"), encoding="utf-8") as f:
        universe = {r["symbol"] for r in csv.DictReader(f)}
    prices = load_prices(universe)
    days = sorted({d for ds, _ in prices.values() for d in ds})
    pos = {d: i for i, d in enumerate(days)}
    cut = (date.fromisoformat(days[-1]) - timedelta(days=REFRESH_DAYS)).isoformat()[:7] + "-01"   # history = before this day

    os.makedirs(CHART, exist_ok=True)
    recent, changed, keep = {}, 0, set()
    for s, (ds, bars) in sorted(prices.items()):
        k = bisect_left(ds, cut)
        if k:
            keep.add(s + ".json")
            changed += save(os.path.join(CHART, s + ".json"), pack(ds[:k], bars[:k], pos))
        if k < len(ds):
            recent[s] = pack(ds[k:], bars[k:], pos)
    for name in set(os.listdir(CHART)) - keep:          # stocks that left the 1,000 most traded
        if name.startswith("I"):                        # indices, made by krx_index.py
            continue
        os.remove(os.path.join(CHART, name))
    save(os.path.join(KR, "recent.json"), {"date": days[-1], "from": cut, "days": days, "stocks": recent})
    print(f"chart files: {len(keep)} stocks before {cut} ({changed} changed), recent.json: {len(recent)} stocks up to {days[-1]}")

    # screener fields with the NEPSE code; turnover is not in the price files, so close x volume is used
    bars = {s: (ds, b, [r[C] * r[V] for r in b]) for s, (ds, b) in prices.items()}
    with open(os.path.join(KR, "index.csv"), encoding="utf-8") as f:
        kospi = {r["date"]: float(r["close"]) for r in csv.DictReader(f)}
    styles.DATA = KR
    styles.MIN_SECTOR = MIN_SECTOR
    styles.load_bars = screen.load_bars = lambda _: bars
    styles.load_index = lambda: (kospi, {})
    styles.main(pages=False)
    screen.main()


if __name__ == "__main__":
    main()
