"""Corporate events for the Chart page: cash dividend, bonus share and right share.

Source: ShareSansar company pages (public). Writes data/events.json:
  {"asof": "YYYY-MM-DD", "ev": {"SYM": [[book_close, "D", bonus_pct, cash_pct, announced, fiscal_year],
                                       [book_close, "R", ratio, issue_price, opens, closes, announced], ...]}}
book_close is "" when the company has announced the event but not yet set the date.

  "rep": {"SYM": [[published, "2083/84 Q1", headline], ... newest first, 8 kept]}   quarterly results
  "exp": {"SYM": [expected date, "2083/84 Q2", last allowed date]}   next results: NEPSE companies do not announce the day,
         so it is the day of the same quarter's report a year ago, else the last day the rules allow (30 days after the quarter)
  "lock": {"SYM": [[date, "P" promoters | "M" mutual funds, % of all shares or 0], ...]}   lock-in end dates, past and coming:
         ShareSansar's lock-in table, corrected by the company's own notice (published about a month before the day)
  "imp": {"SYM": [[date, kind, headline, address], ... newest first]}   important news and notices ShareSansar files under the company (N on the chart), 3 years

The same visit reads the latest quarterly report for the SIP page. Writes data/fundamentals.json:
  {"asof": "YYYY-MM-DD", "co": {"SYM": [{"q": "2083/2084 Q1", "eps", "bv", "npl", "car"}, ... newest first]}}
eps is annualized by ShareSansar. One more quarter is added each time a new report comes; 8 are kept.
"""
import json
import re
import sys
import time
from datetime import date, timedelta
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


# last day of each Nepali quarter in our calendar (month, day; can be a day off), and the days a company has to publish
QUARTER_END, ALLOWED = {1: (10, 17), 2: (1, 14), 3: (4, 13), 4: (7, 16)}, 30


# days in each month of the Nepali years 2080 to 2090; 1 Baisakh 2080 = 14 April 2023
BS_FROM, BS_DAY1 = 2080, date(2023, 4, 14)
BS_LEN = ["31 32 31 32 31 30 30 30 29 29 30 30", "31 32 31 32 31 30 30 30 29 30 29 31", "31 31 32 31 31 31 30 29 30 29 30 30",
          "31 31 32 31 31 31 30 29 30 29 30 30", "31 31 32 31 31 30 30 30 29 30 30 30", "31 32 31 32 30 31 30 30 29 30 30 30",
          "30 32 31 32 31 30 30 30 29 30 30 30", "31 31 32 31 31 31 30 29 30 30 30 30", "30 31 32 32 30 31 30 30 29 30 30 30",
          "30 32 31 32 31 30 30 30 29 30 30 30", "30 32 31 32 31 30 30 30 29 30 30 30"]
BS_LEN = [[int(x) for x in y.split()] for y in BS_LEN]
BS_MONTH = [r"bai?sh?akh", r"je(s?th)a?", r"as(h)?adh?a?", r"sh?rawa?n", r"bhadra?", r"as(h)?w[io]n|as(h)?[ow]*j", r"kartik", r"mang?sh?ir", r"pou?sh?", r"magh", r"(f|ph)algun|fagun", r"chaitra"]


def from_bs(y, m, d):
    """Nepali date -> ours, None outside the table"""
    i = y - BS_FROM
    if not 0 <= i < len(BS_LEN) or not 1 <= d <= BS_LEN[i][m - 1]:
        return None
    return BS_DAY1 + timedelta(days=sum(map(sum, BS_LEN[:i])) + sum(BS_LEN[i][:m - 1]) + d - 1)


def notices(rows):
    """Lock-in end dates in a company's own notices: [[date, "P" or "M"], ...]"""
    out = []
    for r in rows:
        t = " ".join(unescape(strip(r.get("title"))).split())
        if not re.search(r"expir\w* of the lock-?\s?in", t, re.I):
            continue
        m = re.search(r"\bon (\d{1,2})(?:st|nd|rd|th)? ([A-Za-z]+),? (20\d\d)", t)
        mon = next((i + 1 for i, rx in enumerate(BS_MONTH) if re.fullmatch(rx, m.group(2), re.I)), None) if m else None
        d = from_bs(int(m.group(3)), mon, int(m.group(1))) if mon else None
        kind = "P" if re.search(r"promoter", t, re.I) else "M" if re.search(r"mutual fund", t, re.I) else ""
        if d and kind:
            out.append([d.isoformat(), kind])
        elif m:
            print(f"lock-in notice not understood: {t}", file=sys.stderr)
    return out


def locked(sess):
    """ShareSansar's table of companies whose promoter shares are still locked: {sym: [[date, "P"/"M", %], ...]}"""
    cols = ["DT_Row_Index", "symbol", "companyname", "shares", "prom_share", "public_share", "allot_date", "mf_lock_date", "prom_lock_date", "ltp", "date"]
    out, start, total = {}, 0, 1
    while start < total:
        q = {"draw": 1, "start": start, "length": 50, "sector": 0, "type": 1, **{f"columns[{i}][data]": c for i, c in enumerate(cols)}}
        r = sess.get(BASE + "/promoter-lockin", params=q, headers={"X-Requested-With": "XMLHttpRequest"}, timeout=30)
        r.raise_for_status()
        j = r.json()
        total = int(j.get("recordsTotal") or 0)
        if not j.get("data"):
            break
        for x in j["data"]:
            pct = num(re.sub(r"[^\d.]", "", strip(x.get("prom_share_per"))))
            out[strip(x.get("symbol"))] = [e for e in ([day(x.get("mf_lock_date")), "M", 0], [day(x.get("prom_lock_date")), "P", pct]) if e[0]]
        start += 50
    return out


def merge_locks(old, table, said):
    """One date per kind and period; the company's own notice wins over the table, the table over what we had"""
    # The promoters' lock runs 3 years and the mutual funds' 6 months from the same day. When the company's notice shows
    # the table has that day clearly wrong, the promoters' date moves too (NMIC: 27 days off).
    mf = next((e[0] for e in table if e[1] == "M"), None)
    said_mf = next((d for d, k in said if k == "M" and mf and 10 < abs((date.fromisoformat(d) - date.fromisoformat(mf)).days) <= 60), None)
    if said_mf:
        y, m, d = map(int, said_mf.split("-"))
        m += 30
        y, m = y + (m - 1) // 12, (m - 1) % 12 + 1
        table = [[date(y, m, min(d, 28)).isoformat(), "P", e[2]] if e[1] == "P" else e for e in table]
    old = [e for e in old if e[0] < date.today().isoformat() or not table]     # a coming date the table no longer has is out of date
    out = []
    for src in ([e[:2] + [0] for e in said], table, old):
        for e in src:
            same = next((x for x in out if x[1] == e[1] and abs((date.fromisoformat(x[0]) - date.fromisoformat(e[0])).days) <= 60), None)
            if not same:
                out.append(list(e))
            elif not same[2]:
                same[2] = e[2]
    return sorted(out)


# Important company news by the words of the headline: (kind, needs, must not have).
# Sagar wants N only for news that can move the price; every other headline is read in the sidebar.
# So only the first step counts: a deal or its swap ratio, not its approvals and meetings; a stop, not the restart.
IMPORTANT = [
    ("Merger or takeover", r"swap ratio", r"\bwhy\b|\bwho\b|refute|den(y|ies)"),
    ("Merger or takeover", r"\bmerg(er|e|es|ed|ing)\b|\bacqui(re|res|red|ring|sition)\b|swap ratio|\btakeover\b", r"branch|authori[sz]?|auction|\bwhy\b|\bwho\b|furniture|land\b|right to|customer|\bcards?\b|acquiring|(?<!until )\b[as]gm\b|success|approval|green light|unified|commence|listed in|notice regarding|post-merger|following merger|suspen|refute|den(y|ies)|speculation|investment company|capital\b"),
    ("Trading stop", r"(suspen|halt|freez|froze|delist).*\b(trading|transaction|shares?)\b|\b(trading|transaction|shares?)\b.*(suspen|halt|froze|delist)", r"adjust|electric|power|production|generation|internet|margin|\btops\b|delisting$|book clos|joint|to be halted|merger|acquisition|issu(e|ance)\b.*(ipo|public)|public share|\bipo\b|lift|resum|\bends?\b"),
    ("Trouble", r"\barrest|\bfraud|corruption|\bhacked|cyber theft|money launder|blacklist|insolven|bankrupt|\bpenalt|\bfined\b|action against|\blawsuit|investigat|problematic|prompt corrective|embezzl", r"awareness|vigilan|campaign|risks|prevent|training|defaulter|borrower|orientation|supports|movement|initiative|clears|against (these|two|three|four|five|six|seven|eight|nine|ten|\d+|several|some|various)\b|imposed on (development|commercial|microfinance)"),
    ("Damage", r"\b(flood|landslide|fire|explosion|earthquake)s?\b.*(damage|hit|destroy|stop|halt|disrupt|shut)|(damage|destroy|stop|halt|disrupt|shut)\w*\b.*\b(flood|landslide|fire|explosion|earthquake)s?\b|flood hit", r"insur|donat|relief|claim|supplies|famil|branch|undamaged|index|resum|upgrade|telecom|remains shut"),
    ("Management", r"\b(ceo|chief executive|chair(man|person|woman)?)\b.*\b(resign|steps? down|sacked|dismiss|suspend|removed)|\b(resign\w*|dismiss\w*|suspen\w*|removal)\b.*\b(ceo|chief executive|chair(man|person|woman)?)\b", r"\bden(y|ies)\b|baseless|independent director"),
    ("Loss", r"(reports?|rising|huge|heavy) (net )?loss", r"quarter|\bq[1-4]\b"),
]


def important(title):
    """Kind of important news a headline is, "" for everyday news"""
    return next((k for k, yes, no in IMPORTANT if re.search(yes, title, re.I) and not re.search(no, title, re.I)), "")


def first_only(rows, seen=()):
    """One mark per story: the same kind of news again within 7 days of an earlier one is left out. Newest first."""
    out, at = [], [(x[1], x[0]) for x in seen]
    for x in sorted(rows):
        if not any(k == x[1] and abs((date.fromisoformat(x[0]) - date.fromisoformat(d)).days) <= 7 for k, d in at):
            out.append(x)
            at.append((x[1], x[0]))
    return out[::-1]


def own_news(ask, rows, old):
    """Important news ShareSansar files under this company, and its own notices, added to what we have"""
    cols = {"columns[0][data]": "published_date", "columns[1][data]": "title"}
    for start in (0,) if old is not None else (0, 50, 100):       # the first time look further back
        got = ask("/company-news", draw=1, start=start, length=50, **cols).json().get("data") or []
        rows = rows + got
        if len(got) < 50:
            break
    since, out = (date.today() - timedelta(days=1095)).isoformat(), {(x[0], x[2]): x for x in old or []}
    for r in rows:
        t, d = " ".join(unescape(strip(r.get("title"))).split()), day(r.get("published_date"))
        kind = important(t)
        if d and kind:
            a = re.search(r"/(?:newsdetail|announcementdetail)/[^\"'\s<>]+", str(r.get("title")))
            out[(d, t)] = [d, kind, t, a.group(0) if a else ""]
    return first_only([x[0], important(x[2]), *x[2:]] for x in out.values() if x[0] >= since and important(x[2]))


def announcements(ask):
    # the site answers "nothing found" when the columns are missing or more than 50 rows are asked for
    cols = {"columns[0][data]": "published_date", "columns[1][data]": "title"}
    return ask("/company-announcements", draw=1, start=0, length=50, **cols).json().get("data") or []


def results(rows):
    """Quarterly results a company has published, from its announcements: [[date, quarter, headline], ... newest first]"""
    out = {}
    for r in rows:
        title, d = " ".join(unescape(strip(r.get("title"))).split()), day(r.get("published_date"))
        q, fy = re.search(r"\b(1st|2nd|3rd|4th|first|second|third|fourth) quarter", title, re.I), re.search(r"\b(20\d\d)/(?:20)?(\d\d)\b", title)
        if d and q and fy:
            n = {"f": 1, "s": 2, "t": 3}.get(q.group(1)[0].lower()) if q.group(1).isalpha() else int(q.group(1)[0])
            n = 4 if q.group(1).lower() == "fourth" else n
            k = f"{fy.group(1)}/{fy.group(2)} Q{n}"
            if k not in out or d < out[k][0]:       # the first notice of a quarter counts
                out[k] = [d, k, title]
    return sorted(out.values(), reverse=True)[:8]


def expected(rep, today):
    """[expected date, quarter, last allowed date] of the next results, None when unknown or long overdue"""
    if not rep:
        return None
    fy, n = max(r[1] for r in rep).split(" Q")
    y, n = int(fy[:4]), int(n) + 1
    if n > 4:
        y, n = y + 1, 1
    m, d = QUARTER_END[n]
    last = date(y - 57 + (n > 1) if n != 4 else y - 56, m, d) + timedelta(days=ALLOWED)     # 2083 begins in April 2026
    before = next((r[0] for r in rep if r[1] == f"{y - 1}/{y % 100:02d} Q{n}"), None)
    guess = min(date.fromisoformat(before) + timedelta(days=365), last) if before else last
    if guess < today:
        guess = last
    return [guess.isoformat(), f"{y}/{(y + 1) % 100:02d} Q{n}", last.isoformat()] if last >= today else None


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
    was = json.loads(path.read_text()) if path.exists() else {}
    old, rep, exp = was.get("ev", {}), was.get("rep", {}), {}
    sess = requests.Session()
    sess.headers["User-Agent"] = UA
    lock, imp = was.get("lock", {}), was.get("imp", {})
    try:
        table = locked(sess)
    except Exception as e:
        table = {}
        print(f"lock-in table: {e}", file=sys.stderr)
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
                rows = announcements(ask)
                rep[s] = results(rows) or rep.get(s, [])
                lock[s] = merge_locks(lock.get(s, []), table.get(s, []), notices(rows))
                imp[s] = own_news(ask, rows, imp.get(s))
            except Exception as e:
                print(f"{s} results: {e}", file=sys.stderr)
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
    for s in syms:
        x = expected(rep.get(s), date.today())
        if x:
            exp[s] = x
    path.write_text(json.dumps({"asof": date.today().isoformat(), "ev": ev, "rep": {s: r for s, r in rep.items() if r}, "exp": exp, "lock": {s: x for s, x in lock.items() if x}, "imp": imp}, ensure_ascii=False, separators=(",", ":")))
    fpath.write_text(json.dumps({"asof": date.today().isoformat(), "co": co}, separators=(",", ":")))
    print("fundamentals.json:", len(co), "companies,", {k: sum(1 for x in co.values() if k in x[0]) for k, _ in RATIOS})
    up = sum(1 for L in ev.values() for e in L if not e[0] or e[0] > date.today().isoformat())
    print(f"events.json: {len(ev)} stocks, {up} upcoming, {len(fails)} failed; results of {sum(1 for r in rep.values() if r)} stocks, {len(exp)} with an expected date; lock-in: {len(table)} in the table, {sum(1 for x in lock.values() if x)} stocks, {sum(1 for x in lock.values() for e in x if e[0] >= date.today().isoformat())} coming; important notices: {sum(len(x) for x in imp.values())} of {sum(1 for x in imp.values() if x)} stocks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
