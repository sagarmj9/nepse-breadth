# NEPSE Market Breadth

A robot that updates NEPSE market breadth every trading day, using data from nepalstock.com.

- **`data/breadth.csv`**: the daily breadth table, newest first (same columns as the Google Sheet, plus extras).
- **`data/prices.csv`**: daily prices for every listed security (history).
- **`data/nepse_index.csv`**: NEPSE index close, change and turnover.
- **`data/history_prices.csv`**: older daily prices (2019–2025) for normal company shares, imported once from the public dataset [Aabishkar2/nepse-data](https://github.com/Aabishkar2/nepse-data) with `scripts/import_history.py` (NEPSE's own site only keeps about one year).
- **`data/stocks.json`**: per-stock snapshot for the latest day (returns, new highs, RS rating) used by the website lists.
- **`data/breadth_chart.json`**: daily series for the "Breadth charts" section of the Breadth page (drawn by `styles/breadth-charts.js`), written by `scripts/update.py`.
- **`data/marketcap.json`**: market value and number of trades per stock, from NEPSE's price list (`scripts/marketcap.py`), for the Overview page.
- **`data/universe.csv`**: the stocks counted (normal company shares only; no promoter shares, mutual funds or debentures).

It runs automatically at 15:45 and 17:45 Nepal time (GitHub Actions → *Daily NEPSE breadth update*).
To update by hand: **Actions → Daily NEPSE breadth update → Run workflow**.

Note: before 2026 the counts include fewer stocks (about 150 in 2020, 240 in 2024) because some merged/delisted companies are missing from the old data; compare old years using the % columns. NEPSE index change/close are only available from Nov 2025.

For education and personal research only. Not investment advice.

Korea: `kr/` pages are made from the Nepal pages by `scripts/build_pages.py` (run it after editing `breadth.html`, `scan.html` or `chart.html`). `scripts/krx_chart.py` makes the Korea Chart page's files: `data/kr/chart/CODE.json` (older months, rewritten about once a month), `data/kr/recent.json`, `styles.json` and `screen.json` (daily). `kr/indices.html` is written by hand; `scripts/krx_index.py` makes its data from KRX's own index tables (`index_prices/`, `index_members.json`, `indices.json`, `index_recent.json`, `chart/I*.json`).

Pages: `index.html` is the Overview (the front page: the whole market day on one page, built in the browser from files in `data/`). `breadth.html` is the Breadth page, which was the front page before.

Look of the site: `styles/site.css` (colours, font, panels) and `styles/shell.js` (side menu, phone tab bar, theme) are shared by every page except `chart.html`, which keeps its own TradingView-style look. To add a page, link both files as the other pages do and add it to `MENU` in `styles/shell.js`. Fonts: Georgia for page titles and the market read (Gelasio where Georgia is missing), Archivo for the rest (both SIL Open Font License files in `styles/fonts/`).

SIP page (`sip.html`): the maths is in `styles/sip.js`, used by the page and by `scripts/sip.js`, which writes the ranking tables to `data/sip.json`. `scripts/funds.py` collects NAV and dividends of open-ended mutual funds from ShareSansar into `data/funds.json`, and `scripts/events.py` the quarterly company figures (EPS, book value, bad loans, capital) into `data/fundamentals.json`. The page itself is `styles/sip-page.js`, its charts are `styles/zoom-chart.js`. All run in the *Corporate events* workflow.

News panel (Chart page, right side): `scripts/news.py` reads headlines, company announcements, AGMs and open issues from ShareSansar once a day after the market closes (*News and announcements* workflow) and adds the book closures from `data/events.json`. It writes `data/news.json`; only headlines, dates and links are kept.

Events on the Chart page: `data/events.json` also holds each company's published quarterly results (`rep`) and the next expected ones (`exp`, an estimate: last year's day, else 30 days after the quarter). Coming AGMs are read from `data/news.json`.

Important news (N on the Chart page): only headlines that can move the price: a merger or takeover deal and its swap ratio, a trading stop, serious damage, an arrest or penalty, a CEO or chairman leaving, a big loss. Approvals, AGMs, restarts and action against a whole group of banks get no N, and the same kind of news again within 7 days counts once. ShareSansar's news per company goes to `imp` in `data/events.json` (last 3 years), ShareHub Nepal's (about 15 news sites, read from its public sitemap) to `imp` in `data/news.json`. The words that count are in `IMPORTANT` in `scripts/events.py`. ShareHub headlines about listed companies and the market also join the News panel.
