"""Screener fields for the Screener page and the chart's Screener panel: data/screen.json.

Per stock, from adjusted daily bars (same as the Chart page): moving averages today and yesterday (for crossings),
new highs and lows over several periods, volume averages, gap, range, ATR, performance over many periods, up/down streak.
Run after update.py (needs adj.json, history_prices.csv, prices.csv, universe.csv).
"""
import json
from styles import load_bars, rows, path, sma, O, H, L, C, V

SMA_N = (5, 10, 20, 50, 100, 150, 200)
EMA_N = (9, 10, 20, 21, 50, 200)
HL_N = (5, 10, 20, 60, 120, 250)
PERF_N = (5, 10, 20, 60, 125, 250)


def ema_last2(xs, n):
    """EMA today and yesterday (seeded with the first n-bar SMA)."""
    if len(xs) < n + 1:
        return None, None
    k, e = 2 / (n + 1), sum(xs[:n]) / n
    prev = e
    for x in xs[n:]:
        prev, e = e, x * k + e * (1 - k)
    return e, prev


BB_N, BB_K, SQ_LOOK, SQ_NEAR = 20, 2, 120, 1.10


def bb_width(cl, end):
    """Bollinger Band width (upper - lower) / middle * 100 on bar end-1: 20-bar SMA, 2 population standard deviations (as TradingView)."""
    w = cl[end - BB_N:end]
    m = sum(w) / BB_N
    sd = (sum((v - m) ** 2 for v in w) / BB_N) ** 0.5
    return 2 * BB_K * sd / m * 100 if m else None


def squeeze(cl):
    """Squeeze = the bands are within 10% of their narrowest width of the last 120 bars (about 6 months).
    Returns (width today, days the squeeze has lasted; 0 = no squeeze)."""
    if len(cl) < BB_N + SQ_LOOK:
        return None, 0
    ws = [bb_width(cl, e) for e in range(BB_N, len(cl) + 1)]
    days = 0
    for t in range(len(ws) - 1, SQ_LOOK - 2, -1):
        lo = min(ws[t - SQ_LOOK + 1:t + 1])
        if ws[t] is not None and lo is not None and ws[t] <= lo * SQ_NEAR:
            days += 1
        else:
            break
    return ws[-1], days


def r2(x):
    return None if x is None else round(x, 2)


def main():
    universe = {r["symbol"]: r["sector"] for r in rows("universe.csv")}
    bars = load_bars(universe)
    days = sorted({d for ds, _, _ in bars.values() for d in ds})
    last, recent = days[-1], set(days[-10:])
    year = last[:4]
    out = {}
    for s, (ds, b, to) in sorted(bars.items()):
        if ds[-1] not in recent or len(b) < 2:
            continue
        cl, hi, lo, vol = [[r[k] for r in b] for k in (C, H, L, V)]
        c, cy = cl[-1], cl[-2]
        x = {"c": r2(c), "cy": r2(cy), "o": r2(b[-1][O]), "h": r2(hi[-1]), "l": r2(lo[-1]), "v": round(vol[-1]), "vy": round(vol[-2])}
        for n in SMA_N:
            x["s%d" % n], x["s%dy" % n] = r2(sma(cl, n)), r2(sma(cl, n, 1))
        for n in EMA_N:
            e, ey = ema_last2(cl, n)
            x["e%d" % n], x["e%dy" % n] = r2(e), r2(ey)
        nh, nl = [], []
        for n in HL_N:
            if len(hi) > n:
                if hi[-1] >= max(hi[-n - 1:-1]):
                    nh.append(n)
                if lo[-1] <= min(lo[-n - 1:-1]):
                    nl.append(n)
                x["hh%d" % n], x["ll%d" % n] = r2(max(hi[-n:])), r2(min(lo[-n:]))
        if hi[-1] >= max(hi):
            nh.append(0)                       # 0 = all-time high (in our data)
        if lo[-1] <= min(lo):
            nl.append(0)
        x["nh"], x["nl"] = nh, nl
        for n in (10, 20, 50):
            x["va%d" % n] = round(sum(vol[-n:]) / min(n, len(vol)))
        x["gap"] = r2((b[-1][O] / cy - 1) * 100) if cy else None
        x["rng"] = r2((hi[-1] / lo[-1] - 1) * 100) if lo[-1] else None
        tr = [max(hi[i], cl[i - 1]) - min(lo[i], cl[i - 1]) for i in range(max(1, len(cl) - 14), len(cl))]
        x["atr"] = r2(sum(tr) / len(tr) / c * 100) if tr and c else None
        x["p1"] = r2((c / cy - 1) * 100) if cy else None
        for n in PERF_N:
            x["p%d" % n] = r2((c / cl[-n - 1] - 1) * 100) if len(cl) > n else None
        y0 = next((i for i, d in enumerate(ds) if d[:4] == year), None)
        x["pytd"] = r2((c / cl[y0 - 1] - 1) * 100) if y0 else None
        k, st = len(cl) - 1, 0
        while k > 0 and cl[k] != cl[k - 1] and (st == 0 or (cl[k] > cl[k - 1]) == (st > 0)):
            st += 1 if cl[k] > cl[k - 1] else -1
            k -= 1
        x["upd"] = st
        w, sq = squeeze(cl)
        x["bbw"], x["sqd"] = r2(w), sq
        x["to"] = round(to[-1]) if ds[-1] == last else 0
        out[s] = x
    with open(path("screen.json"), "w", encoding="utf-8") as f:
        json.dump({"date": last, "stocks": out}, f, separators=(",", ":"))
    print("screen.json:", len(out), "stocks,", last)


if __name__ == "__main__":
    main()
