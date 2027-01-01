"""
Builds the Korea pages (kr/index.html, kr/scan.html, kr/chart.html) from the Nepal pages (breadth.html, scan.html, chart.html).
Run after every change to breadth.html, scan.html or chart.html:   python scripts/build_pages.py
"""
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), "..")
src = open(os.path.join(ROOT, "breadth.html"), encoding="utf-8").read()

KR_MARKET = '''/*MARKET*/
  const M = {
    data: "../data/kr/", index: "KOSPI", indexB: "KOSDAQ", turnoverNote: "KRW trillion (조원), KOSPI + KOSDAQ", turnoverCol: "Value traded (조원)",
    chart: (x) => "chart.html?s=" + encodeURIComponent(x.s),
    label: (x) => x.n || x.s, copy: (x) => "KRX:" + x.s, minSector: 3, indices: "indices.csv", tvFile: true, cur: "₩", locale: "en-US",
  };
  /*END MARKET*/'''

REPLACE = [
    ('href="styles/site.css"', 'href="../styles/site.css"'),
    ('src="styles/shell.js"', 'src="../styles/shell.js"'),
    ('src="styles/market-read.js"', 'src="../styles/market-read.js"'),
    ("<title>NEPSE Market Breadth · by Sagar</title>", "<title>KRX Market Breadth · by Sagar</title>"),
    ("<h1>NEPSE Market Breadth</h1>", "<h1>KRX Market Breadth</h1>"),
    ('href="data/breadth.csv"', 'href="../data/kr/breadth.csv"'),
    ("Normal company shares only (no mutual funds, debentures or promoter shares).",
     "The 1,000 most-traded KOSPI and KOSDAQ common stocks (no ETFs, preferred shares or SPACs). Turnover is the KOSPI + KOSDAQ value traded."),
    ("Uses the day's intraday high and low, adjusted for bonus shares.",
     "Uses the day's intraday high and low, adjusted for splits and bonus issues."),
    ("(intraday prices, adjusted for bonus shares). Click a name to open it on your Chart page.",
     "(intraday prices). Click a name to open it on your Chart page."),
    ("Tap a sector to list it in Broad momentum below.", "Only sectors with at least three tracked stocks are shown. Tap a sector to list it in Broad momentum below."),
    ("beaten almost every other NEPSE stock", "beaten almost every other tracked KOSPI/KOSDAQ stock"),
    ("Same columns and colours as the Google Sheet, plus 3M and 6M highs/lows.", "Same columns as the Nepal page; the index column is KOSPI."),
    ("<li>Click any stock name to open it on your Chart page. <b>Copy symbols</b> copies the list (e.g. NABIL,NICA,UPPER) so you can paste it into a watchlist on your charting site.</li>",
     "<li>Click any stock name to open it on your Chart page (it has a link to TradingView). <b>Copy symbols</b> copies the list as KRX:005930,KRX:000660,… which you can paste into a TradingView watchlist, or use <b>TradingView file</b> and import it (watchlist menu → Import list).</li>"),
    ("<li>Before 2026 fewer stocks were counted (some merged companies are missing from old data), so compare old years with the % columns. NEPSE index values start from Nov 2025.</li>",
     "<li>History since 2020 counts today's 1,000 most-traded stocks, so older years leave out companies that have since been delisted. The list of stocks is refreshed about once a month.</li>"),
    ("Data: Nepal Stock Exchange (nepalstock.com) daily prices; 2019–2025 history from the public nepse-data dataset.",
     "Data: KRX daily prices and KOSPI/KOSDAQ index via the free FinanceDataReader library."),
    ("Updated automatically every trading day after market close.", "Updated automatically every trading day after the Korean market closes (around 16:45 KST)."),
]

out = re.sub(r"/\*MARKET\*/.*?/\*END MARKET\*/", lambda m: KR_MARKET, src, count=1, flags=re.S)
assert out != src, "market block not found"
# the "Breadth charts" section has Nepal data only
out, n = re.subn(r"[ ]*<!--BCHARTS-->.*?<!--/BCHARTS-->\n+", "", out, flags=re.S)
assert n == 3, "breadth charts blocks: %d" % n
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
    chart: (x) => "chart.html?s=" + encodeURIComponent(x.s),
    tv: (x) => "https://www.tradingview.com/chart/?symbol=KRX%3A" + encodeURIComponent(x.s),
  };
  /*END MARKET*/'''
out = re.sub(r"/\*MARKET\*/.*?/\*END MARKET\*/", lambda m: KR_SCAN_MARKET, scan, count=1, flags=re.S)
for a, b in [
    ("<title>NEPSE Scanner · by Sagar</title>", "<title>KRX Scanner · by Sagar</title>"),
    ("<h1>NEPSE Scanner</h1>", "<h1>KRX Scanner</h1>"),
    ('href="styles/site.css"', 'href="../styles/site.css"'),
    ('src="styles/shell.js"', 'src="../styles/shell.js"'),
    ("Highs use the day's intraday high, adjusted for bonus shares.", "Highs use the day's intraday high. The 1,000 most-traded KOSPI and KOSDAQ stocks; every scan keeps only stocks with a 50-day average volume of at least 100,000 shares."),
]:
    assert a in out, "scan: not found " + a[:50]
    out = out.replace(a, b)
with open(os.path.join(ROOT, "kr", "scan.html"), "w", encoding="utf-8") as f:
    f.write(out)
print("kr/scan.html written")


# ---- Korea chart page (kr/chart.html) from chart.html
page = open(os.path.join(ROOT, "chart.html"), encoding="utf-8").read()
KR_CHART_MARKET = '''/*MARKET*/
  const MK = {
    ex: "KRX", data: "../data/kr/", idx: ["KOSPI", "KOSDAQ"],
    sectors: () => fetch("../data/kr/indices.json", { cache: "no-cache" }).then((r) => { if (!r.ok) throw new Error("indices.json " + r.status); return r.json(); }),
    first: "005930",
    // own watchlists, flags, drawings, compare and screens; indicators and colours start as a copy of the NEPSE chart's
    store: "krchart_", seed: "chart_", own: ["sym", "wl", "flags", "draw", "lines", "cmp", "scr2", "wlsort", "secopen"],
    label: (x) => x.n || x.s, hide: ["c-trades", "c-ev", "adjseg", "ps-adj", "sb-news"],
    adj: false, events: false, journal: false, running: false, news: false,          // no Korean data for these; prices are always split-adjusted
    liq: (x) => x.vavg != null && x.vavg >= 100000,                     // same rule as the Korea scanner
    tv: (s) => "https://www.tradingview.com/chart/?symbol=KRX%3A" + encodeURIComponent(s),
    px: (v) => (MK.dec && v % 1 ? v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : Math.round(v).toLocaleString("en-US")),   // won have no decimals, index points do
    dec: false, setDec: (on) => { MK.dec = on; },
    big: (v) => (v >= 1e12 ? (v / 1e12).toFixed(2) + " T" : v >= 1e9 ? (v / 1e9).toFixed(1) + " B" : v >= 1e6 ? (v / 1e6).toFixed(1) + " M" : v >= 1e3 ? (v / 1e3).toFixed(1) + " K" : String(Math.round(v))),
    tov: (v) => "₩" + MK.big(v), tovMin: 1e9, tovTxt: "₩1 billion", cur: "₩",
    tovUnits: [["auto", "Auto"], ["m", "Million"], ["b", "Billion"], ["t", "Trillion"]],
    // files made by scripts/krx_chart.py: one per stock (older months) + recent.json (newest bars of every stock)
    load: (() => {
      let rec = null, ixr = null;
      const ixRecent = () => (ixr = ixr || fetch("../data/kr/index_recent.json", { cache: "no-cache" }).then((r) => { if (!r.ok) throw new Error("index_recent.json " + r.status); return r.json(); }));
      const recent = () => (rec = rec || fetch("../data/kr/recent.json", { cache: "no-cache" }).then((r) => { if (!r.ok) throw new Error("recent.json " + r.status); return r.json(); }));
      const bars = (p, days) => { if (!p) return []; const skip = new Set(p.x), out = []; let d = p.s;
        p.c.forEach((c, i) => { while (skip.has(d)) d++; out.push({ time: days[d++], open: p.o[i], high: p.h[i], low: p.l[i], close: c, volume: p.v[i] }); }); return out; };
      return {
        reset: () => { rec = ixr = null; },
        // KRX's indices (scripts/krx_index.py): symbols like I1028, files in the same format as the stocks
        indices: () => ixRecent().then((R) => R.items.map(([s, n, ko]) => { const b = bars(R.stocks[s], R.days), z = b[b.length - 1], y = b[b.length - 2]; return { s, n, ko, sec: "Index", idx: true, c: z ? z.close : null, vol: z ? z.volume : null, chg: z && y ? (z.close / y.close - 1) * 100 : null }; })),
        stock: (s) => (/^I\\d{4}$/.test(s) ? ixRecent() : recent()).then((R) => fetch("../data/kr/chart/" + encodeURIComponent(s) + ".json?v=" + R.date).then((r) => (r.ok ? r.json() : null)).catch(() => null)
          .then((h) => bars(h, R.days).filter((b) => b.time < R.from).concat(bars(R.stocks[s], R.days)))),
        index: () => fetch("../data/kr/indices.csv", { cache: "no-cache" }).then((r) => r.text()).then((txt) => {
          const a = new Map(), b = new Map(); txt.trim().split("\\n").slice(1).forEach((l) => { const p = l.trim().split(","); if (+p[1]) a.set(p[0], +p[1]); if (+p[2]) b.set(p[0], +p[2]); });
          return { KOSPI: a, KOSDAQ: b }; }),
      };
    })(),
    scr: { key: "sp_screens_kr", liq: (x) => x.vavg != null && x.vavg >= 100000, F: (P) => {
      const won = [P("Above ₩100 billion", ">=", 100), P("Above ₩10 billion", ">=", 10), P("Above ₩1 billion", ">=", 1), P("Below ₩1 billion", "<=", 1)];
      return {
        c: ["Price", (x) => x.c, "₩", 10000, ">=", "Price & volume", [P("Above ₩100,000", ">=", 100000), P("Above ₩50,000", ">=", 50000), P("Above ₩10,000", ">=", 10000), P("Above ₩1,000", ">=", 1000), P("Below ₩10,000", "<=", 10000), P("Below ₩1,000", "<=", 1000)]],
        to: ["Turnover today", (x) => (x.to == null ? null : x.to / 1e9), "₩ billion", 1, ">=", "Price & volume", won],
        to50: ["Average turnover, 50 days", (x) => (x.to50 == null ? null : x.to50 / 1e9), "₩ billion", 1, ">=", "Price & volume", won],
        sr: ["Sector rank (1 = strongest)", (x) => x.sr, "", 10, "<=", "Trend & strength", [P("Top 5 sectors", "<=", 5), P("Top 10 sectors", "<=", 10), P("Top 20 sectors", "<=", 20)]],
        mrs: ["Relative strength to KOSPI", (x) => (x.st ? x.st.rs : null), "%", 0, ">=", "Trend & strength", [P("Above 0%", ">=", 0), P("Above 10%", ">=", 10), P("Above 20%", ">=", 20), P("Below 0%", "<=", 0)]],
      }; } },
  };
  /*END MARKET*/'''
out = re.sub(r"/\*MARKET\*/.*?/\*END MARKET\*/", lambda m: KR_CHART_MARKET, page, count=1, flags=re.S)
assert out != page, "chart: market block not found"
start, end = page.index("Daily data from the Nepal Stock Exchange"), page.index("Zoom stays the same when you change stock")
for a, b in [
    (page[start:end], "Daily KRX data for the 1,000 most-traded KOSPI and KOSDAQ stocks (2019 to the latest close; updates every trading day after the close; the list of stocks is refreshed about once a month). Prices are adjusted for splits and bonus issues. Turnover is close × volume. "),
    ("Right side: icons open the Watchlist (your lists, holdings, scans and colour flags)", "Right side: icons open the Watchlist (your Korea lists, scans and colour flags; kept apart from your NEPSE ones)"),
    ("RS line = stock ÷ NEPSE", "RS line = stock ÷ KOSPI"),
    ("ƒx Indicators also holds your NepseAlpha indicators", "ƒx Indicators also holds your own indicators"),
    ("My indicators (from NepseAlpha)", "My indicators"),
    ("RS line vs NEPSE", "RS line vs KOSPI"),
    ('title="Compare with a stock or NEPSE"', 'title="Compare with a stock, KOSPI or KOSDAQ"'),
    ('<button class="btn" data-idx="NEPSE" type="button">+ NEPSE index</button>',
     '<button class="btn" data-idx="KOSPI" type="button">+ KOSPI</button><button class="btn" data-idx="KOSDAQ" type="button">+ KOSDAQ</button>'),
    ('title="Indices: NEPSE and sector indices"', 'title="Indices: KOSPI, KOSDAQ and sectors"'),
    ("NEPSE, then each sector (tap to see its stocks)", "KRX indices, then sectors (tap to see the stocks)"),
    ('        <a class="scr-ic" href="screener.html" title="Open the full Screener page" target="_blank" rel="noopener">↗</a>\n', ""),
    ('<a href="scan.html">Scanner</a><a href="journal.html">Journal</a>', '<a href="scan.html">Scanner</a>'),
    ('<a href="./">Overview</a><a href="breadth.html">Breadth</a>', '<a href="./">Breadth</a>'),
    ('<a href="chart.html" aria-current="page" title="Nepal chart"', '<a href="../chart.html" title="Nepal chart"'),
    ('<a href="kr/chart.html" title="Korea chart"', '<a href="chart.html" aria-current="page" title="Korea chart"'),
    ('placeholder="Symbol" autocomplete="off"><button class="btn" id="cmp-add"', 'placeholder="Name or code" autocomplete="off"><button class="btn" id="cmp-add"'),
    ('placeholder="Symbol" aria-label="Find a symbol"', 'placeholder="Find" title="Company name or code" aria-label="Find a stock"'),
    ("Defaults are your NepseAlpha script values.", "Defaults are the same as on your NEPSE chart."),
    ("grid-template-columns: 1fr 460px 46px", "grid-template-columns: 1fr 560px 46px"),      # won prices and company names are longer
    ("font-size: 14px !important; width: 128px;", "font-size: 14px !important; width: 165px;"),
    ('src="vendor/', 'src="../vendor/'), ('src="styles/', 'src="../styles/'),
]:
    assert a in out, "chart: not found " + a[:60]
    out = out.replace(a, b)
out = re.sub(r"<title>[^<]*</title>", "<title>Korea Chart · by Sagar</title>", out, count=1)
with open(os.path.join(ROOT, "kr", "chart.html"), "w", encoding="utf-8") as f:
    f.write(out)
print("kr/chart.html written")
