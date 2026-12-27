"""
Broker buying and selling per stock, from NEPSE's own floorsheet (nepalstock.com).

Runs once after the market closes. NEPSE only serves the latest day, so history grows from the first run.
Writes:
  data/brokers/<date>.json  every broker's net shares and net rupees per stock for that day (last KEEP days)
  data/intra/               15-minute candles, see intraday.py
  data/brokers.json         top net buyers and sellers per stock over 1, 5 and 20 days, for the Brokers page
"""
import json
import os
import sys
import time
from collections import defaultdict

import intraday

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
DAYS_DIR = os.path.join(DATA, "brokers")
KEEP = 60
WINDOWS = (1, 5, 20)
TOP = 5
NAMES = {}      # broker number -> name, filled while reading the trades


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, separators=(",", ":"))


def fetch():
    """All trades of the latest day: contract id -> (symbol, buyer, seller, shares, rupees, date, rate, time)."""
    from nepse import Nepse
    n = Nepse()
    n.setTLSVerification(False)  # NEPSE's SSL certificate issue (library guidance), same as update.py
    url = f"{n.api_end_points['floor_sheet']}?&size=500&sort=contractId,desc"

    def page(k):
        for attempt in range(6):
            try:
                r = n.requestPOSTAPI(url=f"{url}&page={k}", payload_generator=n.getPOSTPayloadIDForFloorSheet)
                if r and r.get("floorsheets"):
                    return r["floorsheets"]
            except Exception as e:  # the site drops requests now and then
                print(f"page {k} attempt {attempt + 1}: {type(e).__name__}: {e}")
            time.sleep(2 + 3 * attempt)
        return None

    first = page(0)
    if not first or not first.get("content"):
        return {}, 0
    day = first["content"][0]["businessDate"][:10]
    if os.path.exists(os.path.join(DAYS_DIR, day + ".json")) and os.path.exists(intraday.path(day)):
        print(f"{day} is already saved.")
        return {}, 0
    trades, pages = {}, first["totalPages"]
    print(f"{first.get('totalElements')} trades on {pages} pages; sample {first['content'][0]}", flush=True)
    for k in range(pages):
        p = first if k == 0 else page(k)
        if p is None:
            raise SystemExit(f"page {k} of {pages} failed, nothing saved")
        for t in p["content"]:
            for side in ("buyer", "seller"):
                NAMES[str(t[side + "MemberId"])] = (t.get(side + "BrokerName") or "").strip()
            trades[t["contractId"]] = (t["stockSymbol"], str(t["buyerMemberId"]), str(t["sellerMemberId"]),
                                       float(t["contractQuantity"]), float(t["contractAmount"]), t["businessDate"][:10],
                                       float(t["contractRate"]), t["tradeTime"])
    return trades, first.get("totalElements") or 0


def day_file(trades, universe):
    net = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))
    total, brokers = defaultdict(float), defaultdict(lambda: [0.0, 0.0])
    day = max(t[5] for t in trades.values())
    for sym, buyer, seller, q, amt, d, *_ in trades.values():
        if sym not in universe or d != day:
            continue
        total[sym] += q
        for b, k in ((buyer, 1), (seller, -1)):
            net[sym][b][0] += k * q
            net[sym][b][1] += k * amt
            brokers[b][0 if k > 0 else 1] += amt
    return {"date": day, "names": {b: NAMES.get(b, "") for b in brokers}, "q": {s: round(v) for s, v in total.items()},
            "net": {s: {b: [round(x[0]), round(x[1])] for b, x in by.items() if round(x[0])} for s, by in net.items()},
            "brokers": {b: [round(x[0]), round(x[1])] for b, x in brokers.items()}}


def summary():
    files = sorted(f for f in os.listdir(DAYS_DIR) if f.endswith(".json"))
    for f in files[:-KEEP]:
        os.remove(os.path.join(DAYS_DIR, f))
    days = []
    for f in files[-max(WINDOWS):]:
        with open(os.path.join(DAYS_DIR, f), encoding="utf-8") as h:
            days.append(json.load(h))
    out = {"date": days[-1]["date"], "days": [d["date"] for d in days], "names": {}, "stocks": {}, "brokers": {}}
    for d in days:
        out["names"].update({b: n for b, n in d.get("names", {}).items() if n})
    for w in WINDOWS:
        use = days[-w:]
        if len(use) < w:
            continue
        net, vol, br = defaultdict(lambda: defaultdict(lambda: [0, 0])), defaultdict(int), defaultdict(lambda: [0, 0])
        for d in use:
            for s, q in d["q"].items():
                vol[s] += q
            for s, by in d["net"].items():
                for b, (q, a) in by.items():
                    net[s][b][0] += q
                    net[s][b][1] += a
            for b, (x, y) in d["brokers"].items():
                br[b][0] += x
                br[b][1] += y
        for s, by in net.items():
            lst = sorted(((b, q, a) for b, (q, a) in by.items() if q), key=lambda t: -t[1])
            buy, sell = [t for t in lst if t[1] > 0][:TOP], [t for t in reversed(lst) if t[1] < 0][:TOP]
            if vol[s]:
                # share of all volume: what the 5 biggest net buyers took minus what the 5 biggest net sellers gave
                b5, s5 = sum(t[1] for t in buy), -sum(t[1] for t in sell)
                out["stocks"].setdefault(s, {})[str(w)] = {"v": vol[s], "b5": round(100 * b5 / vol[s], 1), "s5": round(100 * s5 / vol[s], 1), "buy": buy, "sell": sell}
        out["brokers"][str(w)] = {b: v for b, v in sorted(br.items(), key=lambda t: -(t[1][0] + t[1][1]))}
    write_json(os.path.join(DATA, "brokers.json"), out)
    print(f"brokers.json: {len(out['stocks'])} stocks, {len(days)} days")


def main():
    os.makedirs(DAYS_DIR, exist_ok=True)
    with open(os.path.join(DATA, "universe.csv"), encoding="utf-8") as f:
        universe = {line.split(",")[0] for line in f.read().splitlines()[1:]}
    if "--summary-only" not in sys.argv:
        t0 = time.time()
        trades, expected = fetch()
        print(f"{len(trades)} of {expected} trades in {time.time() - t0:.0f}s")
        if not trades:
            print("Nothing new to save.")
            return
        if len(trades) < 0.98 * expected:
            raise SystemExit("Too many trades missing, nothing saved")
        d = day_file(trades, universe)
        write_json(os.path.join(DAYS_DIR, d["date"] + ".json"), d)
        try:  # the broker data is saved even if the candles fail; the backup run tries them again
            intraday.save(trades, universe, d["date"])
        except Exception as e:
            print(f"::warning::15-minute candles not saved: {type(e).__name__}: {e}")
    summary()


if __name__ == "__main__":
    main()
