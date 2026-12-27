"""
Builds the Korea page (kr/index.html) from the Nepal page (index.html).
Run after every change to index.html:   python scripts/build_pages.py
"""
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), "..")
src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()

KR_MARKET = '''/*MARKET*/
  const M = {
    data: "../data/kr/", index: "KOSPI", indexB: "KOSDAQ", turnoverNote: "KRW trillion (조원), KOSPI + KOSDAQ", turnoverCol: "Value traded (조원)",
    chart: (x) => "https://www.tradingview.com/chart/?symbol=KRX%3A" + encodeURIComponent(x.s),
    label: (x) => x.n || x.s, copy: (x) => "KRX:" + x.s, minSector: 3, indices: "indices.csv", tvFile: true, cur: "₩", locale: "en-US",
  };
  /*END MARKET*/'''

REPLACE = [
    ('<span class="markets jl"><a href="journal.html">Journal</a><a href="chart.html">Chart</a><a href="minervini.html">Styles</a></span>', ''),
    ("<title>NEPSE Market Breadth · by Sagar</title>", "<title>KRX Market Breadth · by Sagar</title>"),
    ("<h1>NEPSE Market Breadth <span", "<h1>KRX Market Breadth <span"),
    ('<span class="markets"><a href="./" aria-current="page">Nepal</a><a href="kr/">Korea</a></span>',
     '<span class="markets"><a href="../">Nepal</a><a href="./" aria-current="page">Korea</a></span>'),
    ('<span class="markets"><a href="scan.html">Scanner →</a></span>', '<span class="markets"><a href="scan.html">Scanner →</a></span>'),
    ('href="data/breadth.csv"', 'href="../data/kr/breadth.csv"'),
    ("Normal company shares only (no mutual funds, debentures or promoter shares).",
     "The 1,000 most-traded KOSPI and KOSDAQ common stocks (no ETFs, preferred shares or SPACs). Turnover is the KOSPI + KOSDAQ value traded."),
    ("Uses the day's intraday high and low, adjusted for bonus shares.",
     "Uses the day's intraday high and low, adjusted for splits and bonus issues."),
    ("(intraday prices, adjusted for bonus shares). Click a name to open it on your Chart page.",
     "(intraday prices). Click a name to open its chart on TradingView."),
    ("doing the work. Click a name to open it on your Chart page.", "doing the work. Click a name to open its chart on TradingView."),
    ("Tap a sector to list it in Broad momentum below.", "Only sectors with at least three tracked stocks are shown. Tap a sector to list it in Broad momentum below."),
    ("beaten almost every other NEPSE stock", "beaten almost every other tracked KOSPI/KOSDAQ stock"),
    ("Same columns and colours as the Google Sheet, plus 3M and 6M highs/lows.", "Same columns as the Nepal page; the index column is KOSPI."),
    ("<li>Click any stock name to open it on your Chart page. <b>Copy symbols</b> copies the list (e.g. NABIL,NICA,UPPER) so you can paste it into a watchlist on your charting site.</li>",
     "<li>Click any stock name to open its chart on TradingView. <b>Copy symbols</b> copies the list as KRX:005930,KRX:000660,… which you can paste into a TradingView watchlist, or use <b>TradingView file</b> and import it (watchlist menu → Import list).</li>"),
    ("<li>Before 2026 fewer stocks were counted (some merged companies are missing from old data), so compare old years with the % columns. NEPSE index values start from Nov 2025.</li>",
     "<li>History since 2020 counts today's 1,000 most-traded stocks, so older years leave out companies that have since been delisted. The list of stocks is refreshed about once a month.</li>"),
    ("Data: Nepal Stock Exchange (nepalstock.com) daily prices; 2019–2025 history from the public nepse-data dataset.",
     "Data: KRX daily prices and KOSPI/KOSDAQ index via the free FinanceDataReader library."),
    ("Updated automatically every trading day after market close.", "Updated automatically every trading day after the Korean market closes (around 16:45 KST)."),
]

out = re.sub(r"/\*MARKET\*/.*?/\*END MARKET\*/", lambda m: KR_MARKET, src, count=1, flags=re.S)
assert out != src, "market block not found"
for a, b in REPLACE:
    assert a in out, "not found: " + a[:60]
    out = out.replace(a, b)

os.makedirs(os.path.join(ROOT, "kr"), exist_ok=True)
with open(os.path.join(ROOT, "kr", "index.html"), "w", encoding="utf-8") as f:
    f.write(out)
print("kr/index.html written")


# ---- Korea scanner page (kr/scan.html) from scan.html
scan = open(os.path.join(ROOT, "scan.html"), encoding="utf-8").read()
KR_SCAN_MARKET = '''/*MARKET*/
  const M = {
    data: "../data/kr/", label: (x) => x.n || x.s, copy: (x) => "KRX:" + x.s, tvFile: true, locale: "en-US",
    // liquidity rule for every scan (Sagar): 50-day average volume at least 100,000 shares
    liq: (x) => x.vavg != null && x.vavg >= 100000,
    liqNote: "50-day avg volume 100K+ shares",
    chart: (x) => "https://www.tradingview.com/chart/?symbol=KRX%3A" + encodeURIComponent(x.s),
  };
  /*END MARKET*/'''
out = re.sub(r"/\*MARKET\*/.*?/\*END MARKET\*/", lambda m: KR_SCAN_MARKET, scan, count=1, flags=re.S)
for a, b in [
    ("<title>NEPSE Scanner · by Sagar</title>", "<title>KRX Scanner · by Sagar</title>"),
    ("<h1>NEPSE Scanner <span", "<h1>KRX Scanner <span"),
    ('<a href="journal.html">Journal</a><a href="chart.html">Chart</a><a href="minervini.html">Styles</a></span></h1>', '</span></h1>'),
    ('<a href="scan.html" aria-current="page">Nepal</a><a href="kr/scan.html">Korea</a>',
     '<a href="../scan.html">Nepal</a><a href="scan.html" aria-current="page">Korea</a>'),
    ("Highs use the day's intraday high, adjusted for bonus shares.", "Highs use the day's intraday high. The 1,000 most-traded KOSPI and KOSDAQ stocks; every scan keeps only stocks with a 50-day average volume of at least 100,000 shares."),
]:
    assert a in out, "scan: not found " + a[:50]
    out = out.replace(a, b)
with open(os.path.join(ROOT, "kr", "scan.html"), "w", encoding="utf-8") as f:
    f.write(out)
print("kr/scan.html written")
