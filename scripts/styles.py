"""
Data for the "Styles" pages (minervini, oneil, stages, sectors, today, screener).

Runs after update.py and uses only files that are already in data/ (no download).
Price and volume rules only: no EPS, sales or other fundamentals.
Writes:
  data/styles.json   one row per stock: averages, Trend Template, bases, stage, volume, plus market direction
  data/sectors.json  equal-weight sector lines: rotation map, returns, seasonality
"""
import csv
import json
import math
import os
from bisect import bisect_left
from collections import defaultdict
from datetime import date
from statistics import mean, median, pstdev

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
O, H, L, C, V = range(5)
BREAKOUT_DAYS = 15      # how many market days back a breakout is still listed
MIN_SECTOR = 1          # sectors with fewer stocks get no rank (Korea overrides this)
BUY_ZONE = 5.0          # % above the pivot that still counts as buyable (O'Neil and Minervini)


def path(name):
    return os.path.join(DATA, name)


def rows(name):
    with open(path(name), encoding="utf-8") as f:
        yield from csv.DictReader(f)


def load_json(name):
    with open(path(name), encoding="utf-8") as f:
        return json.load(f)


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


# ---------- prices ----------
def load_bars(universe):
    """symbol -> (dates, [o, h, l, c, v]) adjusted for bonus and right shares, like the Chart page."""
    raw, turnover = defaultdict(dict), defaultdict(dict)
    for name in ("history_prices.csv", "prices.csv"):
        for r in rows(name):
            s = r["symbol"]
            c = num(r["close"])
            if s not in universe or c <= 0:
                continue
            o, h, l = num(r["open"]) or c, num(r["high"]) or c, num(r["low"]) or c
            v, old = num(r["volume"]), raw[s].get(r["date"])
            if old and old[V] >= v:                 # the same day can be saved twice; keep the fuller one
                continue
            raw[s][r["date"]] = [o, max(o, h, l, c), min(o, h, l, c), c, v]
            turnover[s][r["date"]] = num(r["turnover"])
    adj = load_json("adj.json")
    out = {}
    for s, by in raw.items():
        ds = sorted(by)
        bars = [by[d] for d in ds]
        for d0, f in adj.get(s, []):
            for b in bars[:bisect_left(ds, d0)]:
                for k in (O, H, L, C):
                    b[k] *= f
                b[V] /= f
        out[s] = (ds, bars, [turnover[s][d] for d in ds])
    return out


def load_index():
    """NEPSE closes (rounded history + exact daily file) and volume where we have it."""
    close = {d: c for d, c in load_json("chart/_NEPSE.json")}
    vol = {}
    for r in rows("nepse_index.csv"):
        close[r["date"]] = num(r["close"])
        vol[r["date"]] = num(r["volume"])
    return dict(sorted(close.items())), vol


def sma(xs, n, back=0):
    end = len(xs) - back
    return sum(xs[end - n:end]) / n if end >= n else None


def pct(a, b):
    return round((a / b - 1) * 100, 2) if a is not None and b else None


# ---------- Minervini ----------
def trend_template(cl, hi, lo, rs):
    """The eight Trend Template checks, in book order. None when the stock is too young to judge."""
    if len(cl) < 222:
        return None
    c, m50, m150, m200 = cl[-1], sma(cl, 50), sma(cl, 150), sma(cl, 200)
    low52, high52 = min(lo[-250:]), max(hi[-250:])
    return [int(bool(x)) for x in (
        c > m150 and c > m200, m150 > m200, m200 > sma(cl, 200, 22), m50 > m150 and m50 > m200,
        c > m50, c >= 1.3 * low52, c >= 0.75 * high52, rs is not None and rs >= 70)]


def argmax(xs, a, b):
    return max(range(a, b), key=xs.__getitem__)


def argmin(xs, a, b):
    return min(range(a, b), key=xs.__getitem__)


def contractions(hi, lo, a, t, min_age=4):
    """Pullbacks from the base high at bar a: [(high bar, low bar, depth)], left to right."""
    out, i = [], a
    while t - i >= min_age:
        j = argmin(lo, i + 1, t + 1)
        out.append((i, j, 1 - lo[j] / hi[i]))
        if j >= t:
            break
        i = argmax(hi, j + 1, t + 1)
    return out


def minervini_base(hi, lo, vol, t):
    """VCP, flat base or power play that is ready at bar t. Returns {type, pivot, stop, note} or None."""
    if t < 60:
        return None
    v50 = mean(vol[t - 49:t + 1])
    a = argmax(hi, max(0, t - 130), t + 1)          # base high, at most 26 weeks back
    if t - a >= 15:
        T = contractions(hi, lo, a, t)
        kept = T[:1]
        for z in T[1:]:
            if z[2] <= 0.75 * kept[-1][2]:
                kept.append(z)
        i, _, last = T[-1]
        first = T[0][2]
        w = vol[i + 1:t + 1]
        if (2 <= len(kept) <= 6 and kept[-1] is T[-1] and 0.10 <= first <= 0.35 and last <= 0.10
                and mean(w) < v50 and min(w) < 0.5 * v50):
            return {"type": "VCP", "pivot": hi[i], "stop": min(lo[i + 1:t + 1]),
                    "note": f"{round((t - a) / 5)} wk, {first * 100:.0f}% to {last * 100:.0f}%, {len(kept)} pullbacks"}
        if t - a >= 20 and first <= 0.15 and mean(vol[t - 9:t + 1]) < v50:
            return {"type": "Flat base", "pivot": hi[a], "stop": min(lo[t - 9:t + 1]),
                    "note": f"{round((t - a) / 5)} wk, {first * 100:.0f}% deep"}
    a = argmax(hi, max(0, t - 30), t + 1)           # power play: doubled in 8 weeks, then rests 2 to 6 weeks
    if t - a >= 10 and hi[a] >= 2 * min(lo[max(0, a - 40):a + 1]):
        T = contractions(hi, lo, a, t)
        i, _, last = T[-1]
        if T[0][2] <= 0.25 and last <= 0.10:
            return {"type": "Power play", "pivot": hi[i], "stop": min(lo[i + 1:t + 1]),
                    "note": f"{t - a} days rest, {T[0][2] * 100:.0f}% deep"}
    return None


# ---------- O'Neil ----------
def oneil_base(hi, lo, cl, t):
    """Cup with handle, double bottom or flat base at bar t. Returns {type, pivot, stop, note} or None."""
    if t < 120:
        return None

    def uptrend(a, need):
        return hi[a] >= (1 + need) * min(lo[max(0, a - 120):a + 1])

    a = argmax(hi, max(0, t - 65), t + 1)
    if t - a >= 25:
        depth = 1 - min(lo[a + 1:t + 1]) / hi[a]
        if depth <= 0.15 and uptrend(a, 0.20):
            return {"type": "Flat base", "pivot": hi[a], "note": f"{round((t - a) / 5)} wk, {depth * 100:.0f}% deep"}
    a = argmax(hi, max(0, t - 325), t - 29)
    b = argmin(lo, a + 1, t + 1)
    depth = 1 - lo[b] / hi[a]
    if not uptrend(a, 0.30) or t - a < 35:
        return None
    if 0.12 <= depth <= 0.35 and b < t - 5:
        r = argmax(hi, b + 1, t + 1)                # right side of the cup
        width = r - a
        if 0.90 * hi[a] <= hi[r] <= 1.05 * hi[a] and 0.2 <= (b - a) / width <= 0.8:
            third = lo[b] + (hi[a] - lo[b]) / 3
            rounded = sum(1 for k in range(a, r + 1) if cl[k] <= third) >= max(4, 0.12 * width)
            hl = min(lo[r + 1:t + 1]) if t > r else None
            if rounded and 5 <= t - r <= 40 and 1 - hl / hi[r] <= 0.12 and hl >= (hi[a] + lo[b]) / 2:
                return {"type": "Cup with handle", "pivot": hi[r],
                        "note": f"{round((t - a) / 5)} wk, {depth * 100:.0f}% deep, handle {t - r} days"}
    if 0.15 <= depth <= 0.40 and b - a >= 25 and t - b >= 3:
        b1 = argmin(lo, a + 3, b - 9)               # first low, then a bounce, then a slightly lower low
        m = argmax(hi, b1 + 1, b)
        if lo[b1] <= 1.05 * lo[b] and hi[m] >= 1.10 * lo[b1] and hi[m] < hi[a] and max(hi[b + 1:t + 1]) <= 1.05 * hi[m] \
                and cl[t] >= (lo[b] + hi[m]) / 2:
            return {"type": "Double bottom", "pivot": hi[m], "note": f"{round((t - a) / 5)} wk, {depth * 100:.0f}% deep"}
    return None


def base_state(find, ds, cl, vol):
    """Current base, or else the latest breakout in the last BREAKOUT_DAYS bars."""
    t = len(cl) - 1
    c = cl[t]
    got = None
    for k in range(t, max(60, t - BREAKOUT_DAYS), -1):
        b = find(k - 1)
        if b and cl[k] > b["pivot"] >= cl[k - 1]:
            v50 = mean(vol[k - 50:k])
            got = {**b, "date": ds[k], "vx": round(vol[k] / v50, 2) if v50 else None}
            break
    now = find(t)
    if now and c <= now["pivot"]:
        b = {**now, "state": "near" if c >= 0.95 * now["pivot"] else "base"}
    elif got:
        d = pct(c, got["pivot"])
        b = {**got, "state": "failed" if d < 0 else "zone" if d <= BUY_ZONE else "extended"}
    else:
        return None
    b["dist"] = pct(c, b["pivot"])
    for k in ("pivot", "stop"):
        if k in b:
            b[k] = round(b[k], 1)
    return b


def market_direction(close, vol):
    """O'Neil's M on the NEPSE index: distribution days, rally attempt, follow-through day (own simple version)."""
    ds = [d for d in close if d in vol]
    c, v = [close[d] for d in ds], [vol[d] for d in ds]
    state, low, day1, log, dist = "correction", c[0], None, [], []
    timeline = []
    for i in range(1, len(ds)):
        ch = (c[i] / c[i - 1] - 1) * 100
        dist = [k for k in dist if i - k < 25 and c[i] < c[k] * 1.05]
        if ch <= -0.2 and v[i] > v[i - 1]:
            dist.append(i)
        if state == "correction":
            if c[i] < low:
                low, day1 = c[i], None
            elif day1 is None and ch > 0:
                day1 = i
            if day1 is not None and i - day1 >= 3 and ch >= 1.25 and v[i] > v[i - 1]:
                state, dist, ftd_low = "uptrend", [], low
                log.append([ds[i], "Follow-through day", f"NEPSE +{ch:.1f}% on higher volume, day {i - day1 + 1} of the rally"])
        else:
            m50 = sma(c[:i + 1], 50)
            if c[i] < ftd_low or (len(dist) >= 6 and m50 and c[i] < m50):
                why = "fell below the rally low" if c[i] < ftd_low else f"had {len(dist)} distribution days and closed below the 50-day average"
                state, low, day1 = "correction", c[i], None
                log.append([ds[i], "Correction", "NEPSE " + why])
        timeline.append([ds[i], {"correction": 0, "uptrend": 1}[state] if len(dist) < 5 or state == "correction" else 0.5])
    s = state if state == "correction" or len(dist) < 5 else "pressure"
    return {"state": s, "date": ds[-1], "close": c[-1], "dist": [[ds[k], pct(c[k], c[k - 1])] for k in dist],
            "rallyDay": len(ds) - day1 if state == "correction" and day1 is not None else None,
            "log": log[-8:], "line": [[d, close[d], x] for d, x in timeline][-250:]}


# ---------- Weinstein stages ----------
def week_of(d):
    return date.fromisoformat(d).toordinal() // 7       # weeks start on Sunday


def weekly(ds, cl, vol):
    out = []
    for d, c, v in zip(ds, cl, vol):
        w = week_of(d)
        if out and out[-1][0] == w:
            out[-1][1], out[-1][2] = c, out[-1][2] + v
        else:
            out.append([w, c, v])
    return out


def stages(wk, idx_wk):
    """Stage 1-4 for each week: 30-week average, its 4-week slope and the stage before."""
    c = [w[1] for w in wk]
    out, prev = [], None
    for i in range(len(wk)):
        if i < 34:
            out.append(None)
            continue
        m, m4 = sum(c[i - 29:i + 1]) / 30, sum(c[i - 33:i - 3]) / 30
        slope = (m / m4 - 1) * 100
        if c[i] > m and slope > 0.5:
            s = 2
        elif c[i] < m and slope < -0.5:
            s = 4
        elif prev is None:
            s = 1 if slope < 0 else 3
        else:
            s = 1 if prev in (1, 4) else 3
        out.append((s, m, slope))
        prev = s
    rs = None
    line = [(w[1] / idx_wk[w[0]]) for w in wk if idx_wk.get(w[0])]
    if len(line) >= 52:
        rs = round((line[-1] / mean(line[-52:]) - 1) * 100, 1)   # Mansfield relative strength
    return out, rs


# ---------- candles ----------
def candle(b, trend):
    """Name of the last candle (or last two) when it is one of the common reversal / pause shapes."""
    if len(b) < 2:
        return None
    (o1, h1, l1, c1, _), (o, h, l, c, _) = b[-2], b[-1]
    rng, body = h - l, abs(c - o)
    if rng <= 0:
        return None
    up, dn = h - max(o, c), min(o, c) - l
    if c > o and c1 < o1 and c >= o1 and o <= c1:
        return "Bullish engulfing"
    if c < o and c1 > o1 and c <= o1 and o >= c1:
        return "Bearish engulfing"
    if dn >= 2 * body and up <= 0.25 * rng and body > 0.05 * rng:
        return "Hammer" if trend < 0 else "Hanging man"
    if up >= 2 * body and dn <= 0.25 * rng and body > 0.05 * rng:
        return "Shooting star" if trend > 0 else "Inverted hammer"
    if body <= 0.08 * rng:
        return "Doji"
    if h <= h1 and l >= l1:
        return "Inside day"
    if body >= 0.9 * rng and rng / l >= 0.03:
        return "Full-body up" if c > o else "Full-body down"
    return None


# ---------- sectors ----------
def sector_lines(bars, universe, days):
    """Equal-weight daily index per sector and for all stocks (100 at the start)."""
    chg = defaultdict(lambda: defaultdict(list))
    for s, (ds, b, _) in bars.items():
        # a new listing usually runs to the daily limit for weeks: leave out its first 60 days
        for i in range(1 if ds[0] <= days[5] else 60, len(ds)):
            r = b[i][C] / b[i - 1][C] - 1
            if abs(r) < 0.25:                       # skip data errors and very old gaps
                chg[universe[s]][ds[i]].append(r)
                chg["ALL"][ds[i]].append(r)
    out = {}
    for sec, by in chg.items():
        x, line = 100.0, []
        for d in days:
            x *= 1 + (mean(by[d]) if by.get(d) else 0)
            line.append(x)
        out[sec] = line
    return out


def rotation(line, bench, days, n=14, tail=10):
    """Rotation map points, one per week: strength (vs its own recent average) and its momentum, both around 100."""
    wk = {}
    for d, a, b in zip(days, line, bench):
        wk[week_of(d)] = (d, a / b)
    pts = list(wk.values())
    rs = [p[1] for p in pts]

    def norm(xs):
        out = [None] * len(xs)
        for i in range(len(xs)):
            w = xs[max(0, i - n + 1):i + 1]
            if len(w) == n and None not in w:
                sd = pstdev(w)
                out[i] = 100 + max(-3, min(3, (xs[i] - mean(w)) / sd if sd else 0))
        return out
    ratio = norm(rs)
    ratio = [None if x is None or i < 2 or None in ratio[i - 2:i + 1] else mean(ratio[i - 2:i + 1]) for i, x in enumerate(ratio)]
    mom = [None if i < 4 or ratio[i] is None or ratio[i - 4] is None else 100 + ratio[i] - ratio[i - 4] for i in range(len(ratio))]
    return [[pts[i][0], round(ratio[i], 2), round(mom[i], 2)] for i in range(len(pts)) if mom[i] is not None][-tail:]


def month_returns(days, line):
    last = {}
    for d, x in zip(days, line):
        last[d[:7]] = x
    ks = sorted(last)
    return {b: round((last[b] / last[a] - 1) * 100, 1) for a, b in zip(ks, ks[1:])}


def main(pages=True):
    """pages=False (Korea): only the per-stock rows, for the Screener panel."""
    universe = {r["symbol"]: r["sector"] for r in rows("universe.csv")}
    snap = load_json("stocks.json")
    info = {x["s"]: x for x in snap["stocks"]}
    bars = load_bars(universe)
    close, ivol = load_index()
    days = sorted({d for ds, _, _ in bars.values() for d in ds})
    recent = set(days[-10:])
    idx_wk = {week_of(d): c for d, c in close.items()}
    out, stage_weeks, wk_date = [], defaultdict(lambda: [0, 0, 0, 0]), {}
    for d in days:
        wk_date[week_of(d)] = d
    for s in sorted(bars):
        ds, b, to = bars[s]
        x = info.get(s)
        hi, lo, cl, vol = [[r[k] for r in b] for k in (H, L, C, V)]
        wk = weekly(ds, cl, vol)
        st, mrs = stages(wk, idx_wk)
        for w, z in zip(wk, st):
            if z:
                stage_weeks[w[0]][z[0] - 1] += 1
        if not x or ds[-1] not in recent:
            continue
        c = cl[-1]
        row = {"s": s, "n": x["n"], "sec": x["sec"], "c": x["c"], "chg": x["chg"], "rs": x["rs"], "adr": x["adr"],
               "ret": x["ret"], "fh": x["fromHigh"], "fl": pct(c, min(lo[-250:])), "days": x["days"], "last": ds[-1],
               "ohl": [round(v, 1) for v in b[-1][:3]], "v": round(vol[-1]) if ds[-1] == days[-1] else 0,
               "to": round(to[-1]) if ds[-1] == days[-1] else 0, "to50": round(mean(to[-50:])),
               "vx": x.get("vx"), "hi": x["hi"], "lo": x["lo"],
               "ma": {str(n): pct(c, sma(cl, n)) for n in (10, 20, 50, 150, 200)}}
        up = sum(vol[i] for i in range(max(1, len(cl) - 50), len(cl)) if cl[i] > cl[i - 1])
        dn = sum(vol[i] for i in range(max(1, len(cl) - 50), len(cl)) if cl[i] < cl[i - 1])
        row["ud"] = round(up / dn, 2) if dn else None
        row["tt"] = trend_template(cl, hi, lo, x["rs"])
        row["mb"] = base_state(lambda t: minervini_base(hi, lo, vol, t), ds, cl, vol)
        row["ob"] = base_state(lambda t: oneil_base(hi, lo, cl, t), ds, cl, vol)
        if len(cl) >= 20:
            row["tight"] = round((max(cl[-5:]) / min(cl[-5:]) - 1) * 100, 2)
        row["cdl"] = candle(b, c - (sma(cl, 10) or c)) if ds[-1] == days[-1] else None
        if st and st[-1]:
            k = len(st) - 1
            while k > 0 and st[k - 1] and st[k - 1][0] == st[-1][0]:
                k -= 1
            before = st[k - 1][0] if k > 0 and st[k - 1] else None
            v10 = mean(w[2] for w in wk[max(0, k - 10):k]) if k else 0
            row["st"] = {"s": st[-1][0], "wk": len(st) - k, "from": before, "ma": round(pct(wk[-1][1], st[-1][1]), 1),
                         "slope": round(st[-1][2], 1), "rs": mrs, "since": pct(wk[-1][1], wk[k][1]),
                         "vx": round(wk[k][2] / v10, 1) if v10 else None}
        out.append(row)

    secs = defaultdict(list)
    for r in out:
        secs[r["sec"]].append(r["rs"])
    rank = sorted((k for k in secs if len(secs[k]) >= MIN_SECTOR), key=lambda k: -(median([v for v in secs[k] if v is not None] or [0])))
    for r in out:
        r["sr"] = rank.index(r["sec"]) + 1 if r["sec"] in rank else None

    if not pages:
        with open(path("styles.json"), "w", encoding="utf-8") as f:
            json.dump({"date": days[-1], "stocks": out}, f, ensure_ascii=False, separators=(",", ":"))
        print(f"styles.json: {len(out)} stocks, {days[-1]}")
        return

    weeks = sorted(stage_weeks)[-156:]
    res = {"date": days[-1], "market": market_direction(close, ivol), "stageWeeks": [[wk_date.get(w, ""), *stage_weeks[w]] for w in weeks],
           "stocks": out}
    with open(path("styles.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, separators=(",", ":"))

    # ---- sectors.json
    lines = sector_lines(bars, universe, days)
    allx = lines.pop("ALL")
    k0 = max(0, len(days) - 400)
    look = {"1D": 1, "1W": 5, "1M": 20, "3M": 60, "6M": 125, "1Y": 250}
    sec_out = []
    for sec in sorted(lines):
        ln = lines[sec]
        mem = [r for r in out if r["sec"] == sec]
        sec_out.append({"sec": sec, "n": len(mem), "ret": {k: pct(ln[-1], ln[-1 - n]) for k, n in look.items()},
                        "to": sum(r["to"] for r in mem), "up": sum((r["chg"] or 0) > 0 for r in mem), "dn": sum((r["chg"] or 0) < 0 for r in mem),
                        "a50": round(100 * sum((r["ma"]["50"] or 0) > 0 for r in mem) / max(1, len(mem))),
                        "s2": round(100 * sum((r.get("st") or {}).get("s") == 2 for r in mem) / max(1, len(mem))),
                        "rot": rotation(ln[k0:], allx[k0:], days[k0:]), "season": month_returns(days, ln),
                        "line": [round(x / ln[-250] * 100, 1) for x in ln[-250:]]})
    stock_rot = {}
    pos = {d: i for i, d in enumerate(days)}
    for r in out:
        ds, b, _ = bars[r["s"]]
        if len(ds) < 150:
            continue
        filled, j = [], 0
        for d in days[k0:]:
            while j + 1 < len(ds) and ds[j + 1] <= d:
                j += 1
            filled.append(b[j][C])
        p = rotation(filled, allx[k0:], days[k0:], tail=6)
        first = pos[ds[0]] - k0
        if p and first < len(filled) - 150:
            stock_rot[r["s"]] = [z[1:] for z in p]
    nep = month_returns(list(close), list(close.values()))
    nep.pop(min(nep), None)                          # the first month is only partly in the data
    with open(path("sectors.json"), "w", encoding="utf-8") as f:
        json.dump({"date": days[-1], "days": days[-250:], "all": {k: pct(allx[-1], allx[-1 - n]) for k, n in look.items()},
                   "allLine": [round(x / allx[-250] * 100, 1) for x in allx[-250:]],
                   "sectors": sec_out, "stocks": stock_rot, "nepse": nep}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"styles.json: {len(out)} stocks, {days[-1]}; sectors.json: {len(sec_out)} sectors")


if __name__ == "__main__":
    main()
