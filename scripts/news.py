"""News, company announcements and coming dates for the News panel on the Chart page.

Sources: ShareSansar (public pages) and ShareHub Nepal, which collects the headlines of about 15 news sites (the public list of
news addresses it publishes for search engines). Only headlines, dates and links are kept; the story itself opens on their site.
Writes data/news.json:
  {"at": UTC time of the last check,
   "news": [[date, headline, address, [symbols]], ... newest first],   address "/..." = ShareSansar, else the full one
   "ann":  same for company announcements (monthly NAV notices of mutual funds are left out),
   "cal":  [[date, symbol, kind, text, address], ... soonest first]}   kind: AGM, BOOK, IPO, FPO, RIGHT, FUND
   "imp":  {symbol: [[date, kind, headline, address], ... newest first]}   important company news for the N marks on the chart, kept 3 years
   "hub":  number of the newest ShareHub headline already looked at}
"""
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from html import unescape

import requests

from events import BASE, ROOT, UA, day, first_only, important, strip

OUT = ROOT / "data/news.json"
DAYS, CAP, PAGES = 30, 700, 25      # days and headlines kept; most list pages read in one run (10 headlines each)
FEEDS = {"news": ("/category/latest", "newsdetail"), "ann": ("/announcement", "announcementdetail")}
ISSUES = {1: ("IPO", "IPO"), 2: ("FPO", "FPO"), 3: ("RIGHT", "Right share"), 4: ("FUND", "Mutual fund")}
NAV = re.compile(r"net assets? value|\bNAV\b", re.I)
AGM_COLS = ["DT_Row_Index", "symbol", "companyname", "agm", "venue_time", "bookclose_date", "meeting_date", "agenda"]


# the exchange's company list and the headlines spell the same names differently
SPELL = [("hyropower", "hydropower"), ("hydro power", "hydropower"), ("bittya", "bittiya"), ("lagubitta", "laghubitta"), ("bikash", "bikas"), ("peoples", "people"), ("shangri la", "shangrila"), (" and ", " "),
         ("development bank", "bikas bank"), ("doorsanchar", "telecom"), ("microfinance", "laghubitta")]


def norm(s):
    s = " ".join(re.sub(r"[^a-z0-9]+", " ", re.sub(r"['’](s\b)?", "", s.lower())).split())
    for a, b in SPELL:
        s = s.replace(a, b)
    return s


def names(stocks):
    """[(company name as headlines write it, symbol)], longest first"""
    out = {}
    for x in stocks:
        full = re.sub(r"( (company|co|limited|ltd))+$", "", norm(x["n"]))
        short = re.sub(r" (bittiya sanstha|development|jal ?vidhyut|hydropower)$", "", re.sub(r"( bittiya sanstha)$", "", full))
        for k in (full, short, re.sub(r" laghubitta$", " laghubitta bittiya", short)):
            if len(k.split()) > 1:
                out.setdefault(k, set()).add(x["s"])
    return sorted(((k, next(iter(v))) for k, v in out.items() if len(v) == 1), key=lambda p: -len(p[0]))


def symbols(title, known, syms):
    found, t = [], f" {norm(title)} "
    for k, s in known:
        if f" {k} " in t:
            t = t.replace(f" {k} ", " | ")
            found.append(s)
    if title.upper() != title:
        found += [w for w in re.findall(r"\b[A-Z][A-Z0-9]{2,}\b", title) if w in syms and w != "NRN"]      # NRN in a headline = non-resident Nepali
    return list(dict.fromkeys(found))[:8]


def feed(sess, path, kind, old, since):
    """New headlines on top of the ones we have; reads older pages only until it meets a page it already knows."""
    have, got, url = {r[2] for r in old}, [], BASE + path
    for _ in range(PAGES):
        r = sess.get(url, timeout=30)
        r.raise_for_status()
        rows = []
        for block in r.text.split('featured-news-list')[1:]:
            a = re.search(rf'href="(?:{re.escape(BASE)})?(/{kind}/[^"]+)"[^>]*>\s*<h4[^>]*>(.*?)</h4>', block, re.S)
            d = re.search(r'text-org">\s*\w+, (\w+ \d{1,2}, \d{4})', block)
            if a and d:
                title = " ".join(unescape(strip(a.group(2))).split())
                rows.append([datetime.strptime(d.group(1), "%B %d, %Y").date().isoformat(), title, unescape(a.group(1)), []])
        if not rows:
            raise RuntimeError(f"{path}: no headlines found, the page may have changed")
        got += [x for x in rows if x[2] not in have]
        nxt = re.search(r'href="[^"]*(\?cursor=[^"]+)"[^>]*rel="next"|rel="next"[^>]*href="[^"]*(\?cursor=[^"]+)"', r.text)
        if all(x[2] in have for x in rows) or rows[-1][0] < since or not nxt:
            break
        url = BASE + path + unescape(nxt.group(1) or nxt.group(2))
        time.sleep(1)
    seen, out = set(), []
    for x in got + old:
        if x[2] not in seen and x[0] >= since and not (kind == "announcementdetail" and NAV.search(x[1])):
            seen.add(x[2])
            out.append(x)
    return sorted(out, key=lambda x: x[0], reverse=True)[:CAP]


HUB = "https://sharehubnepal.com"
FIRST, PAGES_HUB = 1200, 220        # first run: ordinary news from this many headlines back; most story pages opened in one run
DULL = re.compile(r"discount|offers?\b|visa\b|\bcards?\b|award|campaign|branch|anniversar|\btrust\b|hospital|blood|scholarship|vacanc|training|workshop|partners? with|felicitat|honou?red|celebrat|customers|locker|furniture|merit|tournament|sponsor|collateral|qr\b|app\b|school|college", re.I)
MARKET = re.compile(r"\bnepse\b|\bsebon\b|securities board|share market|stock market|secondary market|\bipo\b|rights? shares?|bonus shares?|monetary policy|interest rate|brokers?\b|mutual fund|circuit|listed compan|capital gains?", re.I)
SMALL = set("a an and as at by for from in into is its of on or over the to with after before limited ltd company bank".split())


def words(t):
    return {w for w in norm(t).split() if w not in SMALL}


def told(x, rows):
    """Is the same story already in the list? (several sites report the same thing)"""
    w = words(x[1])
    for r in rows:
        if abs((datetime.fromisoformat(r[0]) - datetime.fromisoformat(x[0])).days) <= 2 and (set(x[3]) & set(r[3]) or not x[3] and not r[3]):
            v = words(r[1])
            if len(w & v) >= 0.55 * min(len(w), len(v)):
                return True
    return False


def hub(sess, out, known, syms, since):
    """New ShareHub headlines: company news and market news go in the panel's list, important company news also on the chart."""
    r = sess.get(HUB + "/account/api/v1/sitemap/news.xml", timeout=90)
    r.raise_for_status()
    found = sorted(((int(i), slug) for i, slug in re.findall(r"/news/(\d+)-([^<\s]+)</loc>", r.text)), reverse=True)
    if not found:
        raise RuntimeError("ShareHub: no headlines found, the list may have changed")
    last, first = out.get("hub") or 0, not out.get("hub")
    opened, done = 0, []
    for i, slug in found:
        if i <= last:
            break
        site, _, text = slug.partition("-")
        text = text.replace("-", " ")
        who, kind = symbols(text, known, syms), important(text)
        keep = (who and kind) or (site != "sharesansar" and (who or MARKET.search(text)) and not DULL.search(text) and (not first or i > found[0][0] - FIRST))
        if not keep:
            continue
        if opened >= PAGES_HUB:
            break
        opened += 1
        time.sleep(0.4)
        page = sess.get(f"{HUB}/news/{i}-{slug}", timeout=30)       # the list has no real date and no capitals, the story's page has both
        h, d = re.search(r"<h1[^>]*>(.*?)</h1>", page.text, re.S), re.search(r'"datePublished":"([^"]+?)(?:\.\d+)?Z?"', page.text)
        if not page.ok or not h or not d:
            continue
        when = (datetime.fromisoformat(d.group(1)[:19]) + timedelta(hours=5, minutes=45)).date().isoformat()     # Nepal date
        title = " ".join(unescape(strip(h.group(1))).split())
        done.append((when, title, f"{HUB}/news/{i}-{slug}", list(dict.fromkeys(symbols(title, known, syms) + who))[:8], kind, site))
    if not opened and not first and found[0][0] < last:
        raise RuntimeError("ShareHub: the numbers of the headlines start again")
    out["hub"] = max(last, found[0][0])
    for when, title, url, who, kind, site in sorted(done):
        row = [when, title, url, who]
        if kind and who:
            mark(out, row, kind)
        if site != "sharesansar" and when >= since and not DULL.search(title) and not told(row, out["news"]):
            out["news"].append(row)
    out["news"] = sorted(out["news"], key=lambda x: x[0], reverse=True)[:CAP]
    print(f"ShareHub: {len(found)} headlines, {opened} opened")


def same(when, title, rows):
    """Is this story among [[date, kind, headline, address], ...]?"""
    return told([when, title, "", ["x"]], [[x[0], x[2], x[3], ["x"]] for x in rows])


def mark(out, row, kind):
    when, title, url, who = row
    for s in who:
        have = out["imp"].setdefault(s, [])
        if all(x[3] != url for x in have) and not same(when, title, have):
            have.append([when, kind, title, url])


def table(sess, path, **q):
    r = sess.get(BASE + path, params={"draw": 1, "start": 0, **q}, headers={"X-Requested-With": "XMLHttpRequest"}, timeout=30)
    r.raise_for_status()
    time.sleep(1)
    return r.json()


def agms(sess):
    page = sess.get(BASE + "/agm-list", timeout=30).text
    year = re.search(r'<select[^>]*id="year".*?<option[^>]*value="(\d+)"', page, re.S).group(1)     # newest fiscal year is first
    cols = {f"columns[{i}][data]": c for i, c in enumerate(AGM_COLS)}
    out = []
    for status in (0, -1):          # today, upcoming
        rows = []
        while True:
            j = table(sess, "/agm-list", **cols, year=year, sector=0, listby="AGM_DATE", status=status, start=len(rows), length=50)
            rows += j.get("data") or []
            if not j.get("data") or len(rows) >= int(j.get("recordsTotal") or 0):
                break
        out += rows
    return out


def dividend(b, c):
    return " + ".join(t for t in (f"{b:g}% bonus" if b else "", f"{c:g}% cash" if c else "") if t)


def calendar(sess, syms, today):
    cal, link = [], lambda s: f"/company/{s.lower()}"
    ev = json.loads((ROOT / "data/events.json").read_text())["ev"]
    for s, rows in ev.items():
        for e in rows:
            if e[0] >= today:
                cal.append([e[0], s, "BOOK", "Book closure: " + (dividend(e[2], e[3]) if e[1] == "D" else f"right share {e[2]}"), link(s)])
    closing = {(c[0], c[1]) for c in cal}
    for x in agms(sess):
        s, name = strip(x["symbol"]).upper(), strip(x.get("agm")) or "AGM"
        if s not in syms:
            continue
        met, bc = day(x.get("meeting_date")), day(x.get("bookclose_date"))
        if met >= today:
            cal.append([met, s, "AGM", name, link(s)])
        if bc >= today and (bc, s) not in closing:
            cal.append([bc, s, "BOOK", f"Book closure for {name}", link(s)])
    for t, (kind, label) in ISSUES.items():
        for x in table(sess, "/existing-issues", type=t, length=20).get("data") or []:
            o, c, s = day(x.get("opening_date")), day(x.get("closing_date")), strip(x["company"]["symbol"]).upper()
            who = "" if s in syms else ": " + strip(x["company"]["companyname"])
            a = re.match(rf"{re.escape(BASE)}(/announcementdetail/[^\s:]+?\d{{4}}-\d{{2}}-\d{{2}})", x.get("announcement_link") or "")
            a = a.group(1) if a else link(s)
            if o > today:
                cal.append([o, s, kind, f"{label} opens{who}", a])
            if c >= today:
                cal.append([c, s, kind, f"{label} last day{who}", a])
    return sorted(cal, key=lambda c: (c[0], c[2], c[1]))


def main():
    today = datetime.now(timezone(timedelta(hours=5, minutes=45))).date()
    since = (today - timedelta(days=DAYS)).isoformat()
    stocks = json.loads((ROOT / "data/stocks.json").read_text())["stocks"]
    syms, known = {x["s"] for x in stocks}, names(stocks)
    out = json.loads(OUT.read_text()) if OUT.exists() else {"news": [], "ann": [], "cal": []}
    sess = requests.Session()
    sess.headers["User-Agent"] = UA
    fails = 0
    for k, (path, kind) in FEEDS.items():       # one part failing keeps its last good data
        try:
            out[k] = [[d, t, u, symbols(t, known, syms)] for d, t, u, _ in feed(sess, path, kind, out[k], since)]
        except Exception as e:
            fails += 1
            print(f"{k}: {type(e).__name__}: {e}", file=sys.stderr)
    out.setdefault("imp", {})
    for x in out.get("news", []):
        kind = important(x[1])
        if kind and x[3]:
            mark(out, x, kind)
    try:
        hub(sess, out, known, syms, since)
    except Exception as e:
        fails += 1
        print(f"ShareHub: {type(e).__name__}: {e}", file=sys.stderr)
    old = (today - timedelta(days=1095)).isoformat()
    ours = json.loads((ROOT / "data/events.json").read_text()).get("imp", {})     # stories events.json already marks are not needed twice
    out["imp"] = {s: r for s, r in sorted((s, first_only(([x[0], important(x[2]), *x[2:]] for x in r if x[0] >= old and important(x[2]) and not same(x[0], x[2], ours.get(s, []))), ours.get(s, []))) for s, r in out["imp"].items()) if r}
    try:
        out["cal"] = calendar(sess, syms, today.isoformat())
    except Exception as e:
        fails += 1
        print(f"calendar: {type(e).__name__}: {e}", file=sys.stderr)
    if fails == 4:
        return 1
    out["at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"news.json: {len(out['news'])} news, {len(out['ann'])} announcements, {len(out['cal'])} coming dates, important news for {len(out['imp'])} companies")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
