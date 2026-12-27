"""Corporate events for the Chart page: cash dividend, bonus share and right share.

Source: ShareSansar company pages (public). Writes data/events.json:
  {"asof": "YYYY-MM-DD", "ev": {"SYM": [[book_close, "D", bonus_pct, cash_pct, announced, fiscal_year],
                                       [book_close, "R", ratio, issue_price, opens, closes, announced], ...]}}
book_close is "" when the company has announced the event but not yet set the date.
"""
import json
import re
import sys
import time
from datetime import date
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://www.sharesansar.com"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
SINCE = "2015"


def day(s):
    m = re.search(r"\d{4}-\d{2}-\d{2}", s or "")
    return m.group(0) if m else ""


def num(s):
    try:
        return round(float(str(s).strip()), 2)
    except (TypeError, ValueError):
        return 0


def strip(s):
    return re.sub(r"<[^>]+>", "", "" if s is None else str(s)).strip()


def company(sess, sym):
    html = sess.get(f"{BASE}/company/{sym.lower()}", timeout=30).text
    cid = re.search(r'id="companyid"[^>]*>\s*(\d+)', html)
    tok = re.search(r'name="_token"\s+content="([^"]+)"', html)
    if not cid or not tok:
        raise RuntimeError("company id not found")
    hdr = {"X-CSRF-Token": tok.group(1), "X-Requested-With": "XMLHttpRequest", "Referer": f"{BASE}/company/{sym.lower()}"}
    post = lambda path, n: sess.post(BASE + path, headers=hdr, data={"draw": 1, "start": 0, "length": n, "company": cid.group(1)}, timeout=30).json().get("data") or []
    out = []
    for r in post("/company-dividend", 40):
        bc, ann, b, c = day(strip(r.get("bookclose_date"))), day(strip(r.get("announcement_date"))), num(strip(r.get("bonus_share"))), num(strip(r.get("cash_dividend")))
        if (b or c) and (bc or ann) >= SINCE:
            out.append([bc, "D", b, c, ann, strip(r.get("year"))])
    try:
        rights = post("/company-rightshare", 20)
    except Exception:
        rights = []
    for r in rights:
        bc, op = day(strip(r.get("final_date"))), day(strip(r.get("opening_date")))
        if (bc or op) >= SINCE:
            link = strip(r.get("announcement_link"))
            ann = re.search(r"(\d{4}-\d{2}-\d{2})/?$", link)  # the announcement link ends in its date
            out.append([bc, "R", strip(r.get("ratio_value")), num(strip(r.get("issue_price"))), op, day(strip(r.get("closing_date"))), ann.group(1) if ann else ""])
    return sorted(out, key=lambda e: e[0] or "9")


def main():
    stocks = json.loads((ROOT / "data/stocks.json").read_text())
    stocks = stocks["stocks"] if isinstance(stocks, dict) else stocks
    syms = [s.get("sym") or s.get("s") for s in stocks]
    path = ROOT / "data/events.json"
    old = json.loads(path.read_text()).get("ev", {}) if path.exists() else {}
    sess = requests.Session()
    sess.headers["User-Agent"] = UA
    ev, fails = {}, []
    for i, s in enumerate(syms):
        try:
            got = company(sess, s)
            if got:
                ev[s] = got
        except Exception as e:  # keep the last good data for this stock
            fails.append(s)
            if s in old:
                ev[s] = old[s]
            print(f"{s}: {e}", file=sys.stderr)
        time.sleep(0.3)
    if len(fails) > len(syms) // 2:
        print(f"Too many failures ({len(fails)}), keeping the old file.", file=sys.stderr)
        return 1
    path.write_text(json.dumps({"asof": date.today().isoformat(), "ev": ev}, separators=(",", ":")))
    up = sum(1 for L in ev.values() for e in L if not e[0] or e[0] > date.today().isoformat())
    print(f"events.json: {len(ev)} stocks, {up} upcoming, {len(fails)} failed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
