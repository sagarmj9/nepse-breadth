"""Open-ended mutual funds (the ones made for SIP): daily NAV history and dividends.

Source: ShareSansar's public mutual fund and company pages. Writes data/funds.json:
  {"asof": "YYYY-MM-DD", "funds": {"SYM": {"n": name, "size": rupees, "nav": [[date, nav], ...],
                                           "div": [[book_close, "D", bonus_pct, cash_pct, announced, fiscal_year], ...]}}}
Dividend percent is of the Rs 10 unit. Run after events.py, in the same workflow.
"""
import json
import sys
import time
from datetime import date

import requests

from events import BASE, ROOT, UA, company, day, num, strip

OUT = ROOT / "data/funds.json"
COLS = ["symbol", "companyname", "fund_size", "daily_nav_price", "daily_date"]


def listing(sess):
    q = {"draw": 1, "start": 0, "length": 100, "type": 2}  # 2 = open-ended
    for i, c in enumerate(["DT_Row_Index"] + COLS):
        q.update({f"columns[{i}][data]": c, f"columns[{i}][name]": "", f"columns[{i}][searchable]": "false" if i == 0 else "true",
                  f"columns[{i}][orderable]": "false", f"columns[{i}][search][value]": "", f"columns[{i}][search][regex]": "false"})
    q.update({"search[value]": "", "search[regex]": "false"})
    return sess.get(f"{BASE}/mutual-fund-navs", params=q, timeout=30).json()["data"]


def clean(points):
    """One value a day, without typing mistakes (a single value far from both of its neighbours)."""
    by = {day(p.get("date")): num(p.get("value")) for p in points}
    s = sorted((d, v) for d, v in by.items() if d and v > 0)
    far = lambda a, b: abs(a / b - 1) > 0.25
    return [[d, v] for i, (d, v) in enumerate(s)
            if not (0 < i < len(s) - 1 and far(v, s[i - 1][1]) and far(v, s[i + 1][1]))]


def main():
    old = json.loads(OUT.read_text())["funds"] if OUT.exists() else {}
    sess = requests.Session()
    sess.headers.update({"User-Agent": UA, "X-Requested-With": "XMLHttpRequest"})
    rows = listing(sess)
    if len(rows) < 5:
        print(f"Only {len(rows)} funds came back, keeping the old file.", file=sys.stderr)
        return 1
    funds = {}
    for r in rows:
        s = strip(r["symbol"])
        try:
            pts = sess.get(f"{BASE}/mutual-fund-navs-chart", params={"id": r["companyid"], "criteria": "DAILY"}, timeout=60).json()
            nav = clean(pts)
            if len(nav) < len(old.get(s, {}).get("nav", [])) * 0.9:
                raise RuntimeError(f"only {len(nav)} NAVs, fewer than saved")
            time.sleep(0.5)
            funds[s] = {"n": strip(r["companyname"]), "size": num(r["fund_size"]), "nav": nav, "div": [e for e in company(sess, s) if e[1] == "D"]}
        except Exception as e:  # keep the last good data for this fund
            print(f"{s}: {e}", file=sys.stderr)
            if s in old:
                funds[s] = old[s]
        time.sleep(0.5)
    for s in old:  # a fund missing from today's list is not lost
        funds.setdefault(s, old[s])
    OUT.write_text(json.dumps({"asof": date.today().isoformat(), "funds": funds}, separators=(",", ":"), ensure_ascii=False))
    for s, f in funds.items():
        print(f"{s}: {len(f['nav'])} NAVs {f['nav'][0][0] if f['nav'] else '-'} to {f['nav'][-1][0] if f['nav'] else '-'}, {len(f['div'])} dividends")
    return 0


if __name__ == "__main__":
    sys.exit(main())
