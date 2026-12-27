"""
NEPSE's own sector indices (Banking, Hydropower, ...) and the sector table for the Saturday brief.

Runs after update.py in the daily job, from the same NEPSE library. Writes:
  data/sector_index.csv    date, index name, close: official closing values, from about a year before the first run
  data/sector_brief.json   per sector: index against its 10/20/50-day average, week and month change, and
                           the strong-sectors ranking now against 5 market days ago
Usage: python scripts/sector_index.py            (download, then calculate)
       python scripts/sector_index.py --compute-only
"""
import csv
import json
import os
import sys
import time
from statistics import median

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
INDEX = os.path.join(DATA, "sector_index.csv")
OUT = os.path.join(DATA, "sector_brief.json")

# our sector name -> (NEPSE index id, a word its official name must contain)
SECTORS = {
    "Commercial Banks": (51, "bank"),
    "Hotels And Tourism": (52, "hotel"),
    "Others": (53, "other"),
    "Hydro Power": (54, "hydro"),
    "Development Banks": (55, "development"),
    "Manufacturing And Processing": (56, "manufactur"),
    "Non Life Insurance": (59, "non life"),
    "Finance": (60, "finance"),
    "Tradings": (61, "trading"),
    "Microfinance": (64, "microfinance"),
    "Life Insurance": (65, "life"),
    "Investment": (67, "investment"),
}


def with_retry(fn, *args):
    for attempt in range(5):
        try:
            return fn(*args)
        except Exception as e:  # the site drops requests now and then
            print(f"attempt {attempt + 1}: {type(e).__name__}: {e}")
            time.sleep(3 + 4 * attempt)
    raise SystemExit("NEPSE did not answer, nothing saved")


def read_index():
    if not os.path.exists(INDEX):
        return {}
    with open(INDEX, newline="", encoding="utf-8") as f:
        return {(r["date"], r["sector"]): float(r["close"]) for r in csv.DictReader(f)}


def fetch():
    from nepse import Nepse
    n = Nepse()
    n.setTLSVerification(False)  # NEPSE's SSL certificate issue (library guidance), same as update.py
    is_open = with_retry(n.getMarketStatus).get("isOpen") == "OPEN"
    today = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 5.75 * 3600))

    names = {int(x["id"]): x["index"] for x in with_retry(n.getNepseSubIndices)}
    closes = read_index()
    for sector, (i, word) in SECTORS.items():
        if word not in names.get(i, "").lower().replace("-", " "):
            raise SystemExit(f"index {i} is called {names.get(i)!r}, expected {sector}; all: {names}")
        res = with_retry(n.requestGETAPI, f"/api/nots/index/history/{i}?size=500")
        items = res.get("content", []) if isinstance(res, dict) else res
        for r in items:
            if r.get("closingIndex") and not (is_open and r["businessDate"] == today):
                closes[(r["businessDate"], sector)] = float(r["closingIndex"])
        print(f"{sector}: {names[i]}, {len(items)} days")
    with open(INDEX, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date", "sector", "close"])
        w.writerows([d, s, c] for (d, s), c in sorted(closes.items()))


def index_view(closes, day):
    """Close against its averages, for the sector's days up to `day`."""
    c = [v for d, v in sorted(closes.items()) if d <= day]
    if len(c) < 51 or day not in closes:
        return None
    avg = {n: sum(c[-n:]) / n for n in (10, 20, 50)}
    return {"close": c[-1], "week": round((c[-1] / c[-6] - 1) * 100, 2), "month": round((c[-1] / c[-21] - 1) * 100, 2),
            **{f"a{n}": c[-1] > avg[n] for n in avg}}


def strength(stocks):
    """Same score as the Strong sectors section of the brief: % above 50 DMA + % within 10% of the 52-week high + median RS."""
    groups = {}
    for x in stocks:
        groups.setdefault(x["sec"], []).append(x)
    rows = []
    for sec, a in groups.items():
        above = 100 * sum(x.get("a50") is True for x in a) / len(a)
        near = 100 * sum(x.get("fromHigh") is not None and x["fromHigh"] >= -10 for x in a) / len(a)
        rs = [x["rs"] for x in a if x.get("rs") is not None]
        rs = median(rs) if rs else 0
        rows.append({"sec": sec, "n": len(a), "above50": round(above), "near52": round(near), "rs": round(rs), "score": above + near + rs})
    rows.sort(key=lambda r: (-r["score"], -r["rs"]))
    return {r["sec"]: {**r, "rank": i + 1} for i, r in enumerate(rows)}


def compute():
    def load(name):
        with open(os.path.join(DATA, name), encoding="utf-8") as f:
            return json.load(f)

    latest = load("stocks.json")
    days = sorted({*load("scans/index.json")["dates"], latest["date"]})
    before = days[-6]
    now, old = strength(latest["stocks"]), strength(load(f"scans/{before}.json")["stocks"])

    by_sector = {}
    for (d, s), c in read_index().items():
        by_sector.setdefault(s, {})[d] = c

    out = []
    for sec, r in now.items():
        o = old.get(sec, r)
        up, points = o["rank"] - r["rank"], r["above50"] - o["above50"]
        verdict = ("Improving" if up >= 2 or (points >= 5 and up > -2)
                   else "Weakening" if up <= -2 or points <= -5 else "Holding")
        r.pop("score")
        out.append({**r, "was": o["rank"], "above50Chg": points, "near52Chg": r["near52"] - o["near52"], "verdict": verdict,
                    "index": index_view(by_sector.get(sec, {}), latest["date"])})
    known = [x["index"] for x in out if x["index"]]
    good = sum(x["a10"] and x["a20"] for x in known)
    light = None if len(known) < len(SECTORS) else "red" if good <= 3 else "mixed" if good <= 7 else "green"
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"date": latest["date"], "before": before, "aboveBoth": good, "of": len(known), "light": light, "sectors": out},
                  f, ensure_ascii=False, separators=(",", ":"))
    print(f"sector_brief.json: {latest['date']}, {good} of {len(known)} indices above both averages")


if __name__ == "__main__":
    if "--compute-only" not in sys.argv:
        fetch()
    compute()
