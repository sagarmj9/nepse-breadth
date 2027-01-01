"""Open-ended mutual funds (the ones made for SIP): daily NAV history and dividends.

Source: ShareSansar's public mutual fund and company pages. Writes data/funds.json:
  {"asof": "YYYY-MM-DD", "funds": {"SYM": {"n": name, "size": rupees, "nav": [[date, nav], ...],
                                           "div": [[book_close, "D", bonus_pct, cash_pct, announced, fiscal_year], ...],
                                           "rep": {"m": "Kartik 2083", "stock", "bond", "ipo", "fixed", "bank", "net", "cost"}}}}
rep is the fund's latest monthly report in rupees; cost is its running cost in percent of its size a year.
Dividend percent is of the Rs 10 unit. Run after events.py, in the same workflow.
"""
import json
import re
import sys
import time
from datetime import date

import requests

from events import BASE, ROOT, UA, amount, cells, company, day, num, strip

OUT = ROOT / "data/funds.json"


def listing(sess):
    # type 2 = open-ended; the site only answers for the page sizes of its own table (20 or 50)
    return sess.get(f"{BASE}/mutual-fund-navs", params={"draw": 1, "start": 0, "length": 50, "type": 2}, timeout=30).json()["data"]


def clean(points):
    """One value a day. Drops one-day typing mistakes, and everything before a hole of more than 60 days."""
    by = {day(p.get("date")): num(p.get("value")) for p in points}
    s = sorted((d, v) for d, v in by.items() if d and v > 0)
    off = lambda a, b: abs(a / b - 1)
    s = [x for i, x in enumerate(s) if not (0 < i < len(s) - 1 and off(x[1], s[i - 1][1]) > 0.05
                                            and off(x[1], s[i + 1][1]) > 0.05 and off(s[i - 1][1], s[i + 1][1]) < 0.03)]
    start = max([i + 1 for i in range(len(s) - 1) if (date.fromisoformat(s[i + 1][0]) - date.fromisoformat(s[i][0])).days > 60], default=0)
    return [list(x) for x in s[start:]]


def dated(div, nav):
    """A dividend listed without its book closure: use the day the NAV fell by about that much, in the year after its fiscal year."""
    out = []
    for e in div:
        if not e[0] and e[3] and e[5][:4].isdigit():
            y, want = int(e[5][:4]) - 56, e[3] / 10  # 2080/2081 ends in July 2024; percent of the Rs 10 unit
            falls = [(abs((a[1] - b[1]) / want - 1), b[0]) for a, b in zip(nav, nav[1:]) if f"{y}-07-10" <= b[0] < f"{y + 1}-07-10"]
            if falls and min(falls)[0] < 0.3:
                e = [min(falls)[1]] + e[1:]
        out.append(e)
    return sorted(out, key=lambda e: e[0] or "9")


MONTHS = ["Shrawan", "Bhadra", "Ashwin", "Kartik", "Mangsir", "Poush", "Magh", "Falgun", "Chaitra", "Baishakh", "Jestha", "Ashadh"]  # fiscal year
PARTS = {"stock": r"1\. Investment in Listed", "bond": r"2\. Debentures", "ipo": r"3\. Investment in IPO", "fixed": r"4\. Fixed Income", "bank": r"Bank Balance", "net": r"Net Assets$", "exp": r"Total Expenses"}


def monthly(html):
    rows = cells(html)
    out = {k: next((amount(r[1]) for r in rows if len(r) > 1 and re.match(rx, r[0])), None) for k, rx in PARTS.items()}
    out["m"] = next((r[1] for r in rows if len(r) > 1 and r[0] == "Statement of NAV"), "")
    if not out["net"]:
        return None
    k = next((i + 1 for i, m in enumerate(MONTHS) if out["m"][:3].lower() == m[:3].lower()), 0)
    exp = out.pop("exp")  # adds up from the start of the fiscal year
    out["cost"] = round(exp / out["net"] * 12 / k * 100, 2) if exp and k else None
    return out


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
        had = old.get(s, {"nav": [], "div": []})
        try:
            nav = clean(sess.get(f"{BASE}/mutual-fund-navs-chart", params={"id": r["companyid"], "criteria": "DAILY"}, timeout=60).json())
            if len(nav) < len(had["nav"]) * 0.9:
                raise ValueError(f"only {len(nav)} NAVs, fewer than saved")
        except Exception as e:  # the site has no history for some funds: then it grows by one NAV a day here
            print(f"{s}: no NAV history: {e}", file=sys.stderr)
            nav = had["nav"]
        d, v = day(r.get("daily_date")), num(r.get("daily_nav_price"))
        if v > 0 and d > (nav[-1][0] if nav else ""):
            nav.append([d, v])
        time.sleep(0.5)
        rep = {}
        try:
            seen = lambda ask, html: rep.update(monthly(ask("/company-monthly-report", symbol=s, sector="Mutual Fund").text) or {})
            div = [e for e in company(sess, s, seen) if e[1] == "D"]
        except Exception as e:
            print(f"{s}: no dividends: {e}", file=sys.stderr)
            div = had["div"]
        funds[s] = {"n": strip(r["companyname"]), "size": num(r["fund_size"]), "nav": nav, "div": dated(div, nav), "rep": rep or had.get("rep")}
        time.sleep(0.5)
    for s in old:  # a fund missing from today's list is not lost
        funds.setdefault(s, old[s])
    OUT.write_text(json.dumps({"asof": date.today().isoformat(), "funds": funds}, separators=(",", ":"), ensure_ascii=False))
    for s, f in funds.items():
        print(f"{s}: {len(f['nav'])} NAVs {f['nav'][0][0] if f['nav'] else '-'} to {f['nav'][-1][0] if f['nav'] else '-'}, {len(f['div'])} dividends, report {f.get('rep')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
