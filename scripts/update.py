"""
NEPSE market breadth robot.

Every run:
  1. Downloads any missing trading days of all-stock prices from nepalstock.com
     (first run back-fills from BACKFILL_START).
  2. Downloads NEPSE index history (close, change, turnover).
  3. Recalculates the breadth table and writes data/breadth.csv (newest first).

Universe = normal company shares only: instrumentType "Equity", active, not Mutual Fund.
Promoter shares, mutual funds and debentures are excluded.
"""
import csv
import glob
import json
import os
import sys
import time
from collections import defaultdict, deque
from datetime import date, datetime, timedelta, timezone

DATA = os.path.join(os.path.dirname(__file__), "..", "data")
PRICES = os.path.join(DATA, "prices.csv")
INDEX = os.path.join(DATA, "nepse_index.csv")
UNIVERSE = os.path.join(DATA, "universe.csv")
BREADTH = os.path.join(DATA, "breadth.csv")
HISTORY_PRICES = os.path.join(DATA, "history_prices.csv")      # older years, see import_history.py
HISTORY_TURNOVER = os.path.join(DATA, "history_turnover.csv")
STOCKS_FILE = os.path.join(DATA, "stocks.json")               # per-stock snapshot for the website lists
SCANS_DIR = os.path.join(DATA, "scans")                         # one snapshot per day for the scanner's date picker (None = off)
ADJ_FILE = os.path.join(DATA, "adj.json")                      # bonus/right factors for the Chart page (None = off)
CHART_FILE = os.path.join(DATA, "breadth_chart.json")         # daily series for the "Breadth charts" section (None = off)
INDEX_HISTORY = os.path.join(DATA, "chart", "_NEPSE.json")    # older index closes (2019-2025), [[date, close], ...]
SNAP_DAYS = 60                                                  # how many recent market days keep a snapshot
OUTPUT_START = "2020-01-01"

BACKFILL_START = date(2026, 1, 1)
NEPAL_TZ = timezone(timedelta(hours=5, minutes=45))

PRICE_FIELDS = ["date", "symbol", "open", "high", "low", "close", "prev_close",
                "volume", "turnover", "high52", "low52"]
INDEX_FIELDS = ["date", "close", "change", "pct_change", "turnover", "volume"]

BREADTH_HEADER = [
    "Date",
    "Number of Stocks up 4.5%+ Today",
    "Number of stocks down 4.5%+ Today",
    "Number of stocks up 20%+ in 5 days",
    "Number of stocks down 20%+ in 5 days",
    "Number of Stocks above 20 DMA (Early Signal)",
    "Number of Stocks below 20 DMA (Early Signal)",
    "Number of Stocks above 50 DMA",
    "Number of Stocks below 50 DMA",
    "VOLUME (Turnover, Rs Arba)",
    "NEPSE",
    "% Above 20DMA",
    "% Above 50DMA",
    # extras (for the website later)
    "Up 25%+ in 20 days",
    "Down 25%+ in 20 days",
    "Monthly thrust (net)",
    "New 1M highs",
    "New 1M lows",
    "1M net",
    "New 52W highs",
    "New 52W lows",
    "52W net",
    "NEPSE close",
    "Stocks counted",
    "New 3M highs",
    "New 3M lows",
    "3M net",
    "New 6M highs",
    "New 6M lows",
    "6M net",
]

WARMUP_DAYS = 50
TURNOVER_UNIT = 1e9   # NEPSE turnover shown in Arba (billion rupees); Korea overrides this
WINDOWS = (20, 60, 120, 250)  # 1 month, 3 months, 6 months, 52 weeks (market days)  # need 50 sessions of history before rows are reliable


# ----------------------------------------------------------------------------- io
def read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(fields)
        for r in rows:
            w.writerow([r.get(k, "") for k in fields] if isinstance(r, dict) else r)
    os.replace(tmp, path)


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


# -------------------------------------------------------------------------- fetch
def with_retry(fn, *args, tries=4):
    for i in range(tries):
        try:
            return fn(*args)
        except Exception as e:  # network hiccups / token refresh
            if i == tries - 1:
                raise
            print(f"  retry {i + 1} after error: {e}")
            time.sleep(3 * (i + 1))


def fetch(nepse):
    # Universe
    companies = with_retry(nepse.getCompanyList)
    universe = sorted(
        (c["symbol"], c["sectorName"], c["companyName"])
        for c in companies
        if c.get("instrumentType") == "Equity"
        and c.get("status") == "A"
        and c.get("sectorName") != "Mutual Fund"
    )
    write_csv(UNIVERSE, ["symbol", "sector", "name"],
              [{"symbol": s, "sector": sec, "name": n} for s, sec, n in universe])
    print(f"universe: {len(universe)} stocks")

    # Prices: fetch days after the last stored date
    existing = read_csv(PRICES)
    have_dates = {r["date"] for r in existing}
    last = max(have_dates) if have_dates else None
    start = (date.fromisoformat(last) + timedelta(days=1)) if last else BACKFILL_START
    today_np = datetime.now(NEPAL_TZ).date()
    new_rows = []
    failed = []
    d = start
    while d <= today_np:
        # skip Saturday (NEPSE never trades); other closed days just return nothing
        if d.weekday() != 5:
            try:
                res = with_retry(nepse.getPriceVolumeHistory, d.isoformat())
            except Exception as e:
                # A single bad day must not stop the whole update; it is logged and skipped.
                print(f"{d}: could not download ({type(e).__name__}), skipped")
                failed.append(d.isoformat())
                d += timedelta(days=1)
                continue
            items = res.get("content", []) if isinstance(res, dict) else (res or [])
            for r in items:
                new_rows.append({
                    "date": r["businessDate"], "symbol": r["symbol"],
                    "open": r.get("openPrice"), "high": r.get("highPrice"),
                    "low": r.get("lowPrice"), "close": r.get("closePrice"),
                    "prev_close": r.get("previousDayClosePrice"),
                    "volume": r.get("totalTradedQuantity"),
                    "turnover": r.get("totalTradedValue"),
                    "high52": r.get("fiftyTwoWeekHigh"), "low52": r.get("fiftyTwoWeekLow"),
                })
            if items:
                print(f"{d}: {len(items)} securities")
        d += timedelta(days=1)

    # Don't store today's prices until the market has closed for the day
    if new_rows:
        status = with_retry(nepse.getMarketStatus)
        if status.get("isOpen") == "OPEN":
            todays = today_np.isoformat()
            new_rows = [r for r in new_rows if r["date"] != todays]
            print("market still open: today's prices skipped")

    new_rows = [r for r in new_rows if r["date"] not in have_dates]
    all_rows = existing + new_rows
    all_rows.sort(key=lambda r: (r["date"], r["symbol"]))
    write_csv(PRICES, PRICE_FIELDS, all_rows)
    print(f"prices: {len(new_rows)} new rows, {len(all_rows)} total")
    if failed:
        print(f"WARNING: {len(failed)} day(s) could not be downloaded: {', '.join(failed)}")
        if len(failed) > 5:
            raise SystemExit("Too many failed days - NEPSE may be blocking or down. Nothing saved is lost; try again later.")

    # NEPSE index history (id 58)
    idx = with_retry(nepse.requestGETAPI, "/api/nots/index/history/58?size=500")
    idx_items = idx.get("content", []) if isinstance(idx, dict) else idx
    old_idx = {r["date"]: r for r in read_csv(INDEX)}
    for r in idx_items:
        if not num(r.get("closingIndex")):   # during market hours today's close is still 0
            continue
        old_idx[r["businessDate"]] = {
            "date": r["businessDate"], "close": r.get("closingIndex"),
            "change": r.get("absChange"), "pct_change": r.get("percentageChange"),
            "turnover": r.get("turnoverValue"), "volume": r.get("turnoverVolume"),
            "open": r.get("openIndex"), "high": r.get("highIndex"), "low": r.get("lowIndex"),
        }
    write_csv(INDEX, INDEX_FIELDS + ["open", "high", "low"], sorted(old_idx.values(), key=lambda r: r["date"]))


# ------------------------------------------------------------------------ compute
def compute():
    universe = {r["symbol"] for r in read_csv(UNIVERSE)}
    index = {r["date"]: r for r in read_csv(INDEX)}
    old_turnover = {r["date"]: num(r["turnover"]) for r in read_csv(HISTORY_TURNOVER)}

    # Older history (public dataset, equities only) + official NEPSE data (preferred where both exist)
    by_date = defaultdict(dict)
    history = read_csv(HISTORY_PRICES)
    allowed = universe | {r["symbol"] for r in history}
    price_files = PRICES if isinstance(PRICES, (list, tuple)) else [PRICES]
    for r in history + [row for path in price_files for row in read_csv(path)]:
        if r["symbol"] in allowed and num(r["close"]):
            by_date[r["date"]][r["symbol"]] = r
    dates = sorted(by_date)

    # Companies that no longer exist (merged/delisted) stop being counted after their last trade
    last_seen = {}
    for d in dates:
        for s in by_date[d]:
            last_seen[s] = d
    gone_after = defaultdict(list)
    for s, d in last_seen.items():
        if s not in universe:
            gone_after[d].append(s)

    closes = defaultdict(list)    # symbol -> carried-forward (adjusted) close per market day
    hilo = defaultdict(deque)     # symbol -> [market day, adjusted high, adjusted low] on traded days (last 250)
    # rolling max of highs / min of lows per window (monotonic queues sharing the same entry lists)
    maxq = defaultdict(lambda: {w: deque() for w in WINDOWS})
    minq = defaultdict(lambda: {w: deque() for w in WINDOWS})
    first_day = {}
    last_close = {}
    out = []
    chart_rows = []               # one row per market day for CHART_FILE, see write_chart()
    adjustments = 0
    adj_events = defaultdict(list)  # symbol -> [[date, factor]] bonus/right adjustments, for adjusted charts
    last_highs = {w: set() for w in WINDOWS}
    last_lows = {w: set() for w in WINDOWS}
    traded_days = defaultdict(list)  # symbol -> market-day indexes it traded on
    volhist = defaultdict(lambda: deque(maxlen=61))  # symbol -> last 61 traded days (volume, % change)
    snap_from = len(dates) - (SNAP_DAYS if SCANS_DIR else 1)
    snapshots = []
    for i, d in enumerate(dates):
        today = by_date[d]
        if i >= snap_from:
            last_highs = {w: set() for w in WINDOWS}
            last_lows = {w: set() for w in WINDOWS}
        for s, r in today.items():
            # Bonus/right share adjustment: on the book-closure day NEPSE lowers the
            # "previous close". Scale this stock's older prices by the same factor so the
            # moving averages are not distorted (same as adjusted charts on SastoShare etc).
            pc = num(r["prev_close"])
            if s in last_close and pc and last_close[s] and abs(pc / last_close[s] - 1) > 0.01:
                f = pc / last_close[s]
                closes[s] = [x * f for x in closes[s]]
                for e in hilo[s]:
                    e[1] *= f
                    e[2] *= f
                adjustments += 1
                adj_events[s].append([d, round(f, 6)])
            last_close[s] = num(r["close"])
            first_day.setdefault(s, i)
            traded_days[s].append(i)
            # volume history on traded days: (volume, % change vs previous close)
            vol = num(r.get("volume")) or 0
            pcv = num(r["prev_close"])
            volhist[s].append((vol, (num(r["close"]) / pcv - 1) * 100 if pcv else 0.0))
        for s, c in last_close.items():
            closes[s].append(c)

        up = dn = 0
        adv = dec = 0             # stocks that closed higher / lower than the day before
        adv_vol = dec_vol = 0.0   # shares traded in them
        nh = {w: 0 for w in WINDOWS}
        nl = {w: 0 for w in WINDOWS}
        for s, r in today.items():
            c, p = num(r["close"]), num(r["prev_close"])
            if p:
                ch = (c / p - 1) * 100
                up += ch >= 4.5
                dn += ch <= -4.5
                if c > p:
                    adv += 1
                    adv_vol += num(r["volume"]) or 0
                elif c < p:
                    dec += 1
                    dec_vol += num(r["volume"]) or 0
            # New 1M / 3M / 6M / 52W highs and lows: today's intraday high (low) above (below)
            # every high (low) of the previous 20 / 60 / 120 / 250 market days, bonus-adjusted.
            # The stock must have been listed for the whole period.
            h, l = num(r["high"]) or c, num(r["low"]) or c
            hist = hilo[s]
            while hist and hist[0][0] <= i - 250:
                hist.popleft()
            e_new = [i, h, l]
            for w in WINDOWS:
                mx, mn = maxq[s][w], minq[s][w]
                while mx and mx[0][0] <= i - w:
                    mx.popleft()
                while mn and mn[0][0] <= i - w:
                    mn.popleft()
                if first_day[s] <= i - (w - 1) and mx:
                    is_hi, is_lo = h > mx[0][1], l < mn[0][2]
                    nh[w] += is_hi
                    nl[w] += is_lo
                    if i >= snap_from:
                        if is_hi:
                            last_highs[w].add(s)
                        if is_lo:
                            last_lows[w].add(s)
                while mx and mx[-1][1] <= h:
                    mx.pop()
                mx.append(e_new)
                while mn and mn[-1][2] >= l:
                    mn.pop()
                mn.append(e_new)
            hist.append(e_new)

        u5 = d5 = u20 = d20 = a20 = b20 = a50 = b50 = counted = 0
        a200 = n200 = up_q = dn_q = 0
        for s, cl in closes.items():
            c = cl[-1]
            counted += 1
            if len(cl) >= 6:
                x = (c / cl[-6] - 1) * 100
                u5 += x >= 20
                d5 += x <= -20
            if len(cl) >= 21:
                x = (c / cl[-21] - 1) * 100
                u20 += x >= 25
                d20 += x <= -25
            # "above" needs to beat the average by a hair, so a stock whose price has not moved
            # (close == average) counts as below on every Python version (float rounding differs)
            if len(cl) >= 20:
                m = sum(cl[-20:]) / 20
                above = c > m * (1 + 1e-9)
                a20 += above
                b20 += not above
            if len(cl) >= 50:
                m = sum(cl[-50:]) / 50
                above = c > m * (1 + 1e-9)
                a50 += above
                b50 += not above
            if len(cl) >= 200:
                n200 += 1
                a200 += c > sum(cl[-200:]) / 200 * (1 + 1e-9)
            if len(cl) > QUARTER_DAYS:
                x = (c / cl[-1 - QUARTER_DAYS] - 1) * 100
                up_q += x > 20
                dn_q += x < -20

        if SCANS_DIR and i >= snap_from and i < len(dates) - 1:
            snap = build_stocks(dates, by_date, universe, closes, hilo, first_day, traded_days,
                                last_highs, last_lows, volhist, i, index)
            write_json(os.path.join(SCANS_DIR, d + ".json"), {"date": d, "stocks": snap})
            snapshots.append(d)

        for s in gone_after.get(d, []):
            last_close.pop(s, None)
            closes.pop(s, None)

        if i + 1 < WARMUP_DAYS or d < OUTPUT_START:
            continue
        chart_rows.append({
            "d": d, "net52": nh[250] - nl[250], "adv": adv, "dec": dec, "advVol": adv_vol, "decVol": dec_vol,
            "p20": a20 / (a20 + b20) * 100 if a20 + b20 else None,
            "p50": a50 / (a50 + b50) * 100 if a50 + b50 else None,
            "p200": a200 / n200 * 100 if n200 else None,
            "upQ": up_q if i >= QUARTER_DAYS else None, "dnQ": dn_q if i >= QUARTER_DAYS else None,
        })
        ix = index.get(d, {})
        turnover = num(ix.get("turnover")) or old_turnover.get(d)
        out.append([
            d, up, dn, u5, d5, a20, b20, a50, b50,
            f"{turnover / TURNOVER_UNIT:.3f}" if turnover else "",
            ix.get("change", ""),
            f"{a20 / (a20 + b20) * 100:.2f}%" if a20 + b20 else "",
            f"{a50 / (a50 + b50) * 100:.2f}%" if a50 + b50 else "",
            u20, d20, u20 - d20,
            nh[20], nl[20], nh[20] - nl[20],
            nh[250], nl[250], nh[250] - nl[250],
            ix.get("close", ""), counted,
            nh[60], nl[60], nh[60] - nl[60],
            nh[120], nl[120], nh[120] - nl[120],
        ])

    if dates:
        stocks = build_stocks(dates, by_date, universe, closes, hilo, first_day, traded_days,
                              last_highs, last_lows, volhist, len(dates) - 1, index)
        write_json(STOCKS_FILE, {"date": dates[-1], "stocks": stocks})
        print(f"stocks: {len(stocks)} written, {sum(1 for x in stocks if x['rs'])} with RS rating")
        if SCANS_DIR:
            write_json(os.path.join(SCANS_DIR, dates[-1] + ".json"), {"date": dates[-1], "stocks": stocks})
            snapshots.append(dates[-1])
            for f in glob.glob(os.path.join(SCANS_DIR, "????-??-??.json")):   # drop days older than the window
                if os.path.basename(f)[:10] not in snapshots:
                    os.remove(f)
            write_json(os.path.join(SCANS_DIR, "index.json"), {"dates": sorted(snapshots, reverse=True)})
    out.reverse()  # newest first, like the sheet
    write_csv(BREADTH, BREADTH_HEADER, out)
    print(f"breadth: {len(out)} rows, {out[-1][0] if out else '-'} .. {out[0][0] if out else '-'}, "
          f"{adjustments} bonus/right price adjustments applied")
    # factors for the Chart page's adjusted prices: prices before each date are multiplied by its factor
    if ADJ_FILE:
        write_json(ADJ_FILE, {k: v for k, v in sorted(adj_events.items())})
    if CHART_FILE:
        write_chart(chart_rows, index, old_turnover)


QUARTER_DAYS = 60   # "a quarter" for the momentum dispersion chart, in market days


def write_chart(rows, index, old_turnover):
    """Daily series for the website's "Breadth charts" section: the index (open, high, low where NEPSE gives
    them, close, turnover) and one list per breadth indicator, oldest day first."""
    closes = {}
    if os.path.exists(INDEX_HISTORY):
        with open(INDEX_HISTORY, encoding="utf-8") as f:
            closes = {d: c for d, c in json.load(f)}
    closes.update({d: num(r["close"]) for d, r in index.items() if num(r["close"])})
    rnd = lambda v, n=2: None if v is None else round(v, n)

    # MACD (12/26) of the index with 200-day Bollinger bands (2 standard deviations)
    macd, e12, e26 = {}, None, None
    recent = deque(maxlen=200)
    for k, d in enumerate(sorted(closes)):
        c = closes[d]
        e12 = c if e12 is None else e12 + (c - e12) * 2 / 13
        e26 = c if e26 is None else e26 + (c - e26) * 2 / 27
        if k < 35:                  # the averages need some days to settle
            continue
        recent.append(e12 - e26)
        band = (None, None, None)
        if len(recent) == 200:
            m = sum(recent) / 200
            sd = (sum((v - m) ** 2 for v in recent) / 200) ** 0.5
            band = (m, m + 2 * sd, m - 2 * sd)
        macd[d] = (e12 - e26, *band)

    out = defaultdict(list)
    ad_line = ad_vol = 0
    for r in rows:
        d, adv, dec = r["d"], r["adv"], r["dec"]
        ix = index.get(d, {})
        ad_line += adv - dec
        ad_vol += r["advVol"] - r["decVol"]
        ratio = adv / dec if dec else None
        vol_ratio = r["advVol"] / r["decVol"] if r["decVol"] else None
        turnover = num(ix.get("turnover")) or old_turnover.get(d)
        o, h, l = (num(ix.get(k)) for k in ("open", "high", "low"))
        ohl = (o, h, l) if o and h and l else (None, None, None)
        band = macd.get(d, (None,) * 4)
        for key, v in {
            "date": d, "open": ohl[0], "high": ohl[1], "low": ohl[2], "close": closes.get(d),
            "turnover": rnd(turnover / TURNOVER_UNIT if turnover else None, 3),
            "net52": r["net52"], "adRatio": rnd(ratio, 3), "adLine": ad_line, "adVol": rnd(ad_vol / 1e6),
            "arms": rnd(ratio / vol_ratio if ratio and vol_ratio else None, 3),
            "p20": rnd(r["p20"]), "p50": rnd(r["p50"]), "p200": rnd(r["p200"]), "upQ": r["upQ"], "dnQ": r["dnQ"],
            "macd": rnd(band[0]), "macdMid": rnd(band[1]), "macdUp": rnd(band[2]), "macdLow": rnd(band[3]),
        }.items():
            out[key].append(v)
    write_json(CHART_FILE, out)
    print(f"breadth charts: {len(rows)} days")


RETURN_DAYS = (5, 10, 20, 30, 60, 90, 125, 180, 250)


def volume_stats(vh, traded_today):
    """Today's volume against its normal level, for the volume scans (None if not traded today)."""
    if not traded_today or len(vh) < 11:
        return {}
    vol, chg = vh[-1]
    prev = list(vh)[:-1]
    base = [v for v, _ in prev[-50:]]
    avg50 = sum(base) / len(base) if base else 0
    down10 = [v for v, c in prev[-10:] if c < 0]
    return {
        "vol": int(vol), "vavg": int(avg50), "vx": round(vol / avg50, 2) if avg50 else None,
        "vup": vol > prev[-1][0],                                   # more volume than the previous session
        "pp": chg > 0 and vol > (max(down10) if down10 else 0),     # pocket pivot
    }


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def macd_cross(cl, fast=12, slow=26, sig=9):
    """MACD (12/26/9) crossover on the latest close: mx = 1 MACD crossed above its signal line today,
    -1 crossed below, 0 none; m0 = MACD and signal both above zero today."""
    cl = cl[-400:]
    if len(cl) < slow + sig + 1:
        return {"mx": 0, "m0": False}
    def ema(xs, n):
        k, out = 2 / (n + 1), [xs[0]]
        for x in xs[1:]:
            out.append(out[-1] + k * (x - out[-1]))
        return out
    ef, es = ema(cl, fast), ema(cl, slow)
    m = [a - b for a, b in zip(ef, es)]
    sg = ema(m, sig)
    d0, d1 = m[-2] - sg[-2], m[-1] - sg[-1]
    mx = 1 if d0 <= 0 < d1 else -1 if d0 >= 0 > d1 else 0
    return {"mx": mx, "m0": m[-1] > 0 and sg[-1] > 0}


def sma(xs, n, back=0):
    """Simple average of the n values ending `back` days before the last one (None if too short or gaps)."""
    w = xs[len(xs) - back - n:len(xs) - back] if back else xs[-n:]
    return sum(w) / n if len(w) == n and len(xs) - back >= n and all(w) else None


def index_closes(dates, index, i, n=60):
    """Index close on each of the last n market days up to day i (carried forward; None before data starts)."""
    out, last = [], None
    for d in dates[max(0, i - n - 10):i + 1]:
        v = num(index.get(d, {}).get("close")) if index else None
        last = v or last
        out.append(last)
    return out[-n:]


def manas_rs(cl, ic, ib20):
    """Manas relative strength vs the index (rulebook 12, 75; videos v7 + Groww G14):
    rsm = index below its 20 DMA while the stock is above a RISING 20 DMA (20 DMA higher than 5 days ago);
    rsl = RS line (stock close / index close) above its own 20-day average."""
    m, m5 = sma(cl, 20), sma(cl, 20, 5)
    rsm = bool(ib20) and m is not None and m5 is not None and cl[-1] > m * (1 + 1e-9) and m > m5
    rsl = None
    k = min(len(cl), len(ic))
    if k >= 20:
        line = [c / x if x else None for c, x in zip(cl[-k:], ic[-k:])]
        lm = sma(line, 20)
        rsl = lm is not None and line[-1] > lm * (1 + 1e-9)
    return {"rsm": rsm, "rsl": rsl}


def build_stocks(dates, by_date, universe, closes, hilo, first_day, traded_days, last_highs, last_lows, volhist, i, index=None):
    """Snapshot of every current stock as of market day i (prices as known that day), for the website's stock lists."""
    names = {r["symbol"]: (r["name"], r["sector"]) for r in read_csv(UNIVERSE)}
    today = by_date[dates[i]]
    ic = index_closes(dates, index, i)
    im = sma(ic, 20)
    ib20 = im is not None and ic[-1] < im   # index (NEPSE / KOSPI) closed below its 20 DMA
    stocks = []
    for s in sorted(universe):
        cl = closes.get(s)
        if not cl:
            continue
        c = cl[-1]
        ret = {}
        for n in RETURN_DAYS:
            if len(cl) > n and cl[-1 - n]:
                ret[str(n)] = round((c / cl[-1 - n] - 1) * 100, 2)
        hist = [e for e in hilo.get(s, []) if e[0] > i - 250]
        high52 = max((e[1] for e in hist), default=None)
        high26 = max((e[1] for e in hist if e[0] > i - 126), default=None)
        last20 = [e for e in hist if e[2]][-20:]
        # ADR% (average daily range) = mean of (high / low - 1) over the last 20 traded days (Manas: prefer higher ADR)
        adr = round(sum(e[1] / e[2] - 1 for e in last20) / len(last20) * 100, 2) if len(last20) >= 10 else None
        r = today.get(s)
        chg = None
        if r and num(r["prev_close"]):
            chg = round((num(r["close"]) / num(r["prev_close"]) - 1) * 100, 2)
        recent = sum(1 for d in traded_days.get(s, []) if i - 60 < d <= i)
        stocks.append({
            "s": s, "n": names.get(s, ("", ""))[0], "sec": names.get(s, ("", ""))[1],
            "c": round(c, 2), "chg": chg, "ret": ret,
            "fromHigh": round((c / high52 - 1) * 100, 2) if high52 else None,
            "from26": round((c / high26 - 1) * 100, 2) if high26 else None,
            "adr": adr,
            "hi": [w for w in WINDOWS if s in last_highs[w]],
            "lo": [w for w in WINDOWS if s in last_lows[w]],
            "a20": len(cl) >= 20 and c > sum(cl[-20:]) / 20 * (1 + 1e-9),
            "a50": len(cl) >= 50 and c > sum(cl[-50:]) / 50 * (1 + 1e-9),
            "a200": len(cl) >= 200 and c > sum(cl[-200:]) / 200 * (1 + 1e-9),
            "days": i - first_day.get(s, i) + 1, "traded60": recent,
            **volume_stats((volhist or {}).get(s, ()), r is not None),
            **macd_cross(cl),
            **manas_rs(cl, ic, ib20),
        })
    # RS rating 1-99: weighted 12-month performance, latest 3 months counting double,
    # ranked against every stock listed for a full year that traded on 20+ of the last 60 days
    def perf(st):
        r = st["ret"]
        if "250" not in r or st["traded60"] < 20:
            return None
        q1 = (1 + r["60"] / 100)
        q2 = (1 + r["125"] / 100) / q1
        q3 = (1 + r["180"] / 100) / (1 + r["125"] / 100)
        q4 = (1 + r["250"] / 100) / (1 + r["180"] / 100)
        return 2 * q1 + q2 + q3 + q4
    rated = sorted((perf(st), st["s"]) for st in stocks if perf(st) is not None)
    rank = {sym: k for k, (_, sym) in enumerate(rated)}
    for st in stocks:
        st["rs"] = max(1, min(99, int(rank[st["s"]] / (len(rated) - 1) * 98) + 1)) if st["s"] in rank and len(rated) > 1 else None
    return stocks


if __name__ == "__main__":
    if "--compute-only" not in sys.argv:
        from nepse import Nepse
        n = Nepse()
        n.setTLSVerification(False)  # NEPSE's SSL certificate issue (library guidance)
        fetch(n)
    compute()
