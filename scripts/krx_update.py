"""
Korea (KRX) market breadth robot: KOSPI + KOSDAQ, the ~1,000 most traded common stocks.

Data: FinanceDataReader (free) - stock list, sectors, daily prices per stock, KOSPI/KOSDAQ index.
Breadth is calculated with the same code as NEPSE (scripts/update.py compute()).

Usage:
    python scripts/krx_update.py            # daily update (first run back-fills from 2019)
    python scripts/krx_update.py --rerank   # force a fresh pick of the 1,000 most traded stocks

Files (data/kr/):
    universe.csv            the stocks counted (symbol = 6-digit code, Korean name, sector)
    prices/YYYY-MM.csv      daily prices, one file per month
    index.csv               KOSPI close / change and KOSPI+KOSDAQ trading value
    indices.csv             KOSPI and KOSDAQ closes (for the website headline)
    breadth.csv, stocks.json  the results the website reads
"""
import csv
import glob
import math
import os
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import FinanceDataReader as fdr

sys.path.insert(0, os.path.dirname(__file__))
import update as U  # noqa: E402  (shared breadth calculation)

KR = os.path.join(os.path.dirname(__file__), "..", "data", "kr")
PRICE_DIR = os.path.join(KR, "prices")
UNIVERSE = os.path.join(KR, "universe.csv")
INDEX = os.path.join(KR, "index.csv")
INDICES = os.path.join(KR, "indices.csv")
PICKED = os.path.join(KR, "universe_date.txt")   # when the universe was last picked
START = "2019-01-01"
TOP_N = 1000
RERANK_DAYS = 30            # pick the most traded stocks again about once a month
KST = timezone(timedelta(hours=9))
FIELDS = ["date", "symbol", "open", "high", "low", "close", "prev_close", "volume"]


def num(x):
    try:
        x = float(x)
        return None if math.isnan(x) else x
    except (TypeError, ValueError):
        return None


def now_kst():
    return datetime.now(KST)


def fetch(code, start, tries=3):
    for k in range(tries):
        try:
            df = fdr.DataReader(code, start)
            rows = []
            for d, r in df.iterrows():
                c = num(r.get("Close"))
                if not c:
                    continue
                ch = num(r.get("Change"))
                prev = round(c / (1 + ch), 2) if ch is not None and ch > -1 else ""
                o, h, l, v = (num(r.get(k)) for k in ("Open", "High", "Low", "Volume"))
                rows.append({"date": d.strftime("%Y-%m-%d"), "symbol": code, "open": int(o or c), "high": int(h or c),
                             "low": int(l or c), "close": int(c), "prev_close": prev, "volume": int(v or 0)})
            return rows
        except Exception as e:
            if k == tries - 1:
                print(f"  {code}: failed ({type(e).__name__}: {str(e)[:80]})")
                return None
            time.sleep(2 * (k + 1))


def fetch_many(codes, start, workers=8):
    out = {}
    with ThreadPoolExecutor(workers) as ex:
        for code, rows in zip(codes, ex.map(lambda c: fetch(c, start), codes)):
            if rows is not None:
                out[code] = rows
    return out


def industries():
    """Company code -> KRX industry (e.g. 반도체 제조업); text after ';' dropped to keep it short."""
    desc = fdr.StockListing("KRX-DESC")
    out = {}
    for _, r in desc.iterrows():
        ind = r.get("Industry")
        if isinstance(ind, str) and ind.strip():
            out[str(r["Code"])] = ind.split(";")[0].strip()
    return out


def candidates():
    """KOSPI + KOSDAQ common stocks (no preferred shares, SPACs or KONEX), with industry."""
    lst = fdr.StockListing("KRX")
    sector = industries()
    out = {}
    for _, r in lst.iterrows():
        code, name, market = str(r["Code"]), str(r["Name"]), str(r["Market"])
        if not market.startswith(("KOSPI", "KOSDAQ")):
            continue
        if not code.isdigit() or not code.endswith("0") or "스팩" in name:
            continue
        sec = sector.get(code)
        out[code] = {"symbol": code, "name": name, "sector": sec if isinstance(sec, str) and sec else "기타"}
    return out


def traded_value(rows, days=60):
    rows = rows[-days:]
    return sum(r["close"] * r["volume"] for r in rows) / max(1, len(rows))


def read_prices():
    rows = []
    for path in sorted(glob.glob(os.path.join(PRICE_DIR, "*.csv"))):
        rows.extend(U.read_csv(path))
    return rows


def write_prices(rows):
    by_month = defaultdict(list)
    for r in rows:
        by_month[r["date"][:7]].append(r)
    os.makedirs(PRICE_DIR, exist_ok=True)
    for month, rs in by_month.items():
        rs.sort(key=lambda r: (r["date"], r["symbol"]))
        U.write_csv(os.path.join(PRICE_DIR, month + ".csv"), FIELDS, rs)


def pick_universe(cands, recent):
    ranked = sorted(cands, key=lambda c: -traded_value(recent.get(c, [])))
    return [c for c in ranked if recent.get(c)][:TOP_N]


def main():
    force = "--rerank" in sys.argv
    os.makedirs(KR, exist_ok=True)
    today = now_kst()
    # don't keep today's prices before the close has settled (KRX closes 15:30 KST)
    cutoff = today.date().isoformat() if today.hour * 60 + today.minute >= 16 * 60 else (today.date() - timedelta(days=1)).isoformat()

    universe_rows = U.read_csv(UNIVERSE)
    universe = {r["symbol"]: r for r in universe_rows}
    try:
        age = (today.date() - date.fromisoformat(open(PICKED).read().strip())).days
    except (OSError, ValueError):
        age = 999
    prices = read_prices()

    if not universe or force or age > RERANK_DAYS:
        print("picking the most traded stocks ...")
        cands = candidates()
        print(f"candidates: {len(cands)} KOSPI+KOSDAQ common stocks")
        recent_start = (today.date() - timedelta(days=120)).isoformat()
        recent = fetch_many(list(cands), recent_start)
        chosen = pick_universe(list(cands), recent)
        new_universe = {c: cands[c] for c in chosen}
        have_history = {r["symbol"] for r in prices}
        need_full = [c for c in chosen if c not in have_history]
        print(f"universe: {len(chosen)} stocks; downloading full history for {len(need_full)} of them")
        full = fetch_many(need_full, START)
        keep = set(chosen)
        prices = [r for r in prices if r["symbol"] in keep]
        for rows in full.values():
            prices.extend(rows)
        universe = new_universe
        U.write_csv(UNIVERSE, ["symbol", "sector", "name"], [universe[c] for c in sorted(universe)])
        with open(PICKED, "w") as f:
            f.write(today.date().isoformat())
    else:
        # daily: refresh the last ~2 weeks for every stock in the universe
        last = max((r["date"] for r in prices), default=START)
        start = (date.fromisoformat(last) - timedelta(days=14)).isoformat()
        fresh = fetch_many(list(universe), start)
        print(f"daily: {len(fresh)} of {len(universe)} stocks downloaded from {start}")
        replace = {(r["date"], r["symbol"]) for rows in fresh.values() for r in rows}
        prices = [r for r in prices if (r["date"], r["symbol"]) not in replace]
        for rows in fresh.values():
            prices.extend(rows)
        if len(fresh) < len(universe) * 0.8:
            raise SystemExit("Too many stocks failed to download - data source may be down; nothing saved.")

    # keep industries up to date (one small request)
    try:
        ind = industries()
        for c, row in universe.items():
            if ind.get(c):
                row["sector"] = ind[c]
        U.write_csv(UNIVERSE, ["symbol", "sector", "name"], [universe[c] for c in sorted(universe)])
    except Exception as e:
        print("industry refresh skipped:", e)

    prices = [r for r in prices if r["date"] <= cutoff]
    write_prices(prices)
    print(f"prices: {len(prices)} rows up to {max(r['date'] for r in prices)}")

    # KOSPI / KOSDAQ index
    ks = fdr.DataReader("KS11", START)
    kq = fdr.DataReader("KQ11", START)
    kq_close = {d.strftime("%Y-%m-%d"): r for d, r in kq.iterrows()}
    idx_rows, both = [], []
    prev = None
    for d, r in ks.iterrows():
        day = d.strftime("%Y-%m-%d")
        if day > cutoff:
            continue
        close = num(r.get("Close"))
        if not close:
            continue
        amount = num(r.get("Amount")) or 0
        q = kq_close.get(day)
        if q is not None:
            amount += num(q.get("Amount")) or 0
        idx_rows.append({"date": day, "close": round(close, 2),
                         "change": round(close - prev, 2) if prev else "",
                         "pct_change": round((close / prev - 1) * 100, 2) if prev else "",
                         "turnover": amount or "", "volume": num(r.get("Volume")) or ""})
        kq_c = num(q.get("Close")) if q is not None else None
        both.append({"date": day, "kospi": round(close, 2), "kosdaq": round(kq_c, 2) if kq_c else ""})
        prev = close
    U.write_csv(INDEX, U.INDEX_FIELDS, idx_rows)
    U.write_csv(INDICES, ["date", "kospi", "kosdaq"], both)

    # breadth, with the shared NEPSE code
    U.UNIVERSE = UNIVERSE
    U.PRICES = sorted(glob.glob(os.path.join(PRICE_DIR, "*.csv")))
    U.INDEX = INDEX
    U.HISTORY_PRICES = os.path.join(KR, "none.csv")
    U.HISTORY_TURNOVER = os.path.join(KR, "none.csv")
    U.BREADTH = os.path.join(KR, "breadth.csv")
    U.STOCKS_FILE = os.path.join(KR, "stocks.json")
    U.SCANS_DIR = os.path.join(KR, "scans")   # day-picker snapshots (last 60 market days)
    U.ADJ_FILE = None         # NEPSE's file; krx_chart.py adjusts the Korean chart prices itself
    U.CHART_FILE = None       # the "Breadth charts" section is on the Nepal page only
    U.TURNOVER_UNIT = 1e12   # KRW trillion (조원)
    U.OUTPUT_START = "2020-01-01"
    U.compute()


if __name__ == "__main__":
    main()
