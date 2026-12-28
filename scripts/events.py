"""Corporate events for the Chart page: cash dividend, bonus share and right share.

Source: ShareSansar company pages (public). Writes data/events.json:
  {"asof": "YYYY-MM-DD", "ev": {"SYM": [[book_close, "D", bonus_pct, cash_pct, announced, fiscal_year],
                                       [book_close, "R", ratio, issue_price, opens, closes, announced], ...]}}
book_close is "" when the company has announced the event but not yet set the date.

The same visit reads the latest quarterly report for the SIP page. Writes data/fundamentals.json:
  {"asof": "YYYY-MM-DD", "co": {"SYM": [{"q": "2083/2084 Q1", "eps", "bv", "npl", "car"}, ... newest first]}}
eps is annualized by ShareSansar. One more quarter is added each time a new report comes; 8 are kept.
"""
import json
import re
import sys
import time
from datetime import date
from html import unescape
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


KEEP = 8  # quarters
# label in the report -> our name; the wording differs from sector to sector
RATIOS = [("eps", r"(annuali[sz]ed )?(basic )?earnings? per share"), ("bv", r"net ?worth( per share| \(value per share\))"), ("npl", r"non-performing loan"), ("car", r"capital fund to rwa")]


def visit(sess, sym):
    """Open a company page; returns a function that asks the site for one of the company's tables, and the page."""
    html = sess.get(f"{BASE}/company/{sym.lower()}", timeout=30).text
    cid = re.search(r'id="companyid"[^>]*>\s*(\d+)', html)
    tok = re.search(r'name="_token"\s+content="([^"]+)"', html)
    if not cid or not tok:
        raise RuntimeError("company id not found")
    hdr = {"X-CSRF-Token": tok.group(1), "X-Requested-With": "XMLHttpRequest", "Referer": f"{BASE}/company/{sym.lower()}"}

    def ask(path, **data):
        r = sess.post(BASE + path, headers=hdr, data={"company": cid.group(1), **data}, timeout=30)
        r.raise_for_status()
        return r
    return ask, html


def cells(html):
    """[[cell text, ...] per table row]"""
    return [[unescape(strip(c)).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)] for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)]


def amount(s):
    """'1,234.50' or '(12.5)' -> number, None when it is not one"""
    m = re.fullmatch(r"\(?-?[\d,]*\.?\d+\)?%?", s.strip())
    if not m:
        return None
    v = float(re.sub(r"[^\d.]", "", s))
    return -v if "-" in s or "(" in s else v


def quarter(ask, html, sym):
    sec = re.search(r'id="sector"[^>]*>([^<]*)<', html)
    rows = cells(ask("/company-quarterly-report", symbol=sym, sector=unescape(sec.group(1)).strip() if sec else "").text)
    when = next((m for r in rows for c in r for m in [re.search(r"(\d)\w\w Quarter (\d{4}/\d{4})", c)] if m), None)
    if not when:
        return None
    out = {"q": f"{when.group(2)} Q{when.group(1)}"}
    for r in rows:
        if len(r) < 2 or amount(r[1]) is None:
            continue
        for k, rx in RATIOS:
            if k not in out and re.match(rx, r[0], re.I):
                out[k] = amount(r[1])
    # some reports call a one-quarter EPS "annualized": work it out from the profit so far and the share capital
    find = lambda rx: next((amount(r[1]) for r in rows if len(r) > 1 and re.match(rx, r[0], re.I) and amount(r[1])), None)
    profit, capital = find(r"(profit for the period$|net profit(/ ?\(loss\))?( for the (year|period))?$)"), find(r"(equity )?share capital$|paid ?up capital$")
    if "eps" in out and profit and capital:
        so_far = profit / (capital / 100)
        year = so_far * 4 / int(when.group(1))
        near = lambda a, b: abs(a - b) <= abs(b) * 0.1
        if near(out["eps"], so_far) and not near(out["eps"], year):
            out["eps"] = round(year, 2)
    return out if len(out) > 1 else None


def company(sess, sym, seen=None):
    ask, html = visit(sess, sym)
    if seen is not None:
        seen(ask, html)
    post = lambda path, n: ask(path, draw=1, start=0, length=n).json().get("data") or []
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
    fpath = ROOT / "data/fundamentals.json"
    co = json.loads(fpath.read_text())["co"] if fpath.exists() else {}
    for i, s in enumerate(syms):
        def report(ask, html, s=s):  # a missing report must not cost us the events
            try:
                q = quarter(ask, html, s)
                if q:
                    co[s] = sorted([q] + [x for x in co.get(s, []) if x["q"] != q["q"]], key=lambda x: x["q"], reverse=True)[:KEEP]
            except Exception as e:
                print(f"{s} report: {e}", file=sys.stderr)
        try:
            got = company(sess, s, report)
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
    fpath.write_text(json.dumps({"asof": date.today().isoformat(), "co": co}, separators=(",", ":")))
    print("fundamentals.json:", len(co), "companies,", {k: sum(1 for x in co.values() if k in x[0]) for k, _ in RATIOS})
    up = sum(1 for L in ev.values() for e in L if not e[0] or e[0] > date.today().isoformat())
    print(f"events.json: {len(ev)} stocks, {up} upcoming, {len(fails)} failed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
