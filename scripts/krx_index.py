"""
KRX's own indices for the Korea Indices page (kr/indices.html) and the Korea Chart page. Runs after krx_update.py and krx_chart.py.

Source: KRX's own statistics (data.krx.co.kr), read with FinanceDataReader's polite reader (one request at a time).
KRX blocks an address for a day when it asks for too much, so a run never makes more than BUDGET extra requests: a normal day
needs about 10, and new indices or stock lists that don't fit wait for the next run.

  data/kr/index_prices/YYYY-MM.csv   daily candles of every index (date, code, open, high, low, close, volume)
  data/kr/index_members.json         the stocks inside each index
  data/kr/indices.json               what the Indices page and the chart's Indices panel read
  data/kr/chart/I1028.json           candles for the chart, older months (same format as the stocks, "I" + KRX's code)
  data/kr/index_recent.json          names, last price and newest candles of every index
"""
import csv
import glob
import json
import os
from bisect import bisect_left
from collections import defaultdict
from datetime import date, timedelta

from FinanceDataReader.krx._http import krx_json
from FinanceDataReader.krx.data import KrxIndexReader

from krx_chart import CHART, REFRESH_DAYS, pack, save

KR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "kr")
PRICES = os.path.join(KR, "index_prices")
RECENT = os.path.join(KR, "index_recent.json")
MEMBERS = os.path.join(KR, "index_members.json")
OUT = os.path.join(KR, "indices.json")
MEMBER_DAYS = 7         # read the stocks inside each sector again after this many days
MAX_GAP = 15            # more missing days than this: read the history again instead of the daily tables
BUDGET = 170            # extra requests in one run (history and stock lists)
PAGE_DAYS = 500         # days of closes in indices.json
SPANS = ("5", "20", "60", "125", "250")   # market days, same as the other pages (1W 1M 3M 6M 1Y)

# KRX's daily table (01 = KRX, 02 = KOSPI, 03 = KOSDAQ, 04 = themes) that holds each group of indices.
# (code, KRX's own name, English name)
GROUPS = [
    ("major", "Major indices", [
        ("02", "1001", "코스피", "KOSPI"), ("03", "2001", "코스닥", "KOSDAQ"),
        ("02", "1028", "코스피 200", "KOSPI 200"), ("03", "2203", "코스닥 150", "KOSDAQ 150"),
        ("01", "5300", "KRX 300", "KRX 300"), ("01", "5042", "KRX 100", "KRX 100"), ("01", "5600", "KTOP 30", "KTOP 30"),
        ("01", "5302", "코리아 밸류업 지수", "Korea Value-up"),
        ("02", "1034", "코스피 100", "KOSPI 100"), ("02", "1035", "코스피 50", "KOSPI 50"),
        ("02", "1002", "코스피 대형주", "KOSPI large caps"), ("02", "1003", "코스피 중형주", "KOSPI mid caps"),
        ("02", "1004", "코스피 소형주", "KOSPI small caps"),
        ("03", "2002", "코스닥 대형주", "KOSDAQ large caps"), ("03", "2003", "코스닥 중형주", "KOSDAQ mid caps"),
        ("03", "2004", "코스닥 소형주", "KOSDAQ small caps"), ("03", "2189", "코스닥 글로벌", "KOSDAQ Global"),
    ]),
    ("krx", "KRX sectors", [
        ("01", "5044", "KRX 반도체", "Semiconductors"), ("01", "5064", "KRX 정보기술", "Information technology"),
        ("01", "5043", "KRX 자동차", "Autos"), ("01", "5045", "KRX 헬스케어", "Healthcare"),
        ("01", "5046", "KRX 은행", "Banks"), ("01", "5054", "KRX 증권", "Securities firms"), ("01", "5056", "KRX 보험", "Insurance"),
        ("01", "5048", "KRX 에너지화학", "Energy and chemicals"), ("01", "5049", "KRX 철강", "Steel"),
        ("01", "5055", "KRX 기계장비", "Machinery"), ("01", "5052", "KRX 건설", "Construction"), ("01", "5057", "KRX 운송", "Transport"),
        ("01", "5051", "KRX 방송통신", "Media and telecom"), ("01", "5063", "KRX K콘텐츠", "K-content"),
        ("01", "5061", "KRX 경기소비재", "Consumer discretionary"), ("01", "5062", "KRX 필수소비재", "Consumer staples"),
        ("01", "5065", "KRX 유틸리티", "Utilities"),
    ]),
    ("theme", "Themes", [
        ("04", "5450", "KRX AI 반도체 지수", "AI chips"), ("04", "5412", "KRX 2차전지 TOP 10 지수", "Batteries top 10"),
        ("04", "5451", "KRX 조선 TOP10 지수", "Shipbuilding top 10"), ("04", "5456", "KRX K-AI 방산TOP5+ 지수", "Defence"),
        ("04", "5448", "KRX-Akros AI 전력인프라 지수", "AI power grid"), ("04", "5449", "KRX 코리아 소버린 AI 지수", "Sovereign AI"),
        ("04", "5413", "KRX 바이오 TOP 10 지수", "Bio top 10"), ("04", "5414", "KRX 인터넷 TOP 10 지수", "Internet top 10"),
        ("04", "5415", "KRX 게임 TOP 10 지수", "Games top 10"), ("04", "5421", "KRX 전기차 Top 15", "Electric cars top 15"),
        ("04", "5422", "KRX 반도체 Top 15", "Chips top 15"), ("04", "5453", "KRX K-AI 반도체TOP2+ 지수", "AI chips top 2+"),
        ("04", "5454", "KRX K-AI 2차전지 지수", "AI batteries"), ("04", "5455", "KRX K-AI 바이오테크코스닥 지수", "AI biotech KOSDAQ"),
        ("04", "5452", "KRX 기술이전 바이오 지수", "Bio licensing"), ("04", "5411", "KRX BBIG 지수", "Battery, bio, internet, games"),
        ("04", "5420", "KRX 블루칩 25", "Blue chips 25"), ("04", "2431", "코스닥 TOP 10 지수", "KOSDAQ top 10"),
        ("04", "2432", "코스닥 TOP 15 지수", "KOSDAQ top 15"), ("04", "1163", "코스피 고배당 50", "High dividend 50"),
        ("04", "1164", "코스피 배당성장 50", "Dividend growth 50"), ("04", "1170", "KRX-Akros 고배당주 20 지수", "High dividend 20"),
        ("04", "1359", "코스피 200 금융 고배당 TOP 10 지수", "Financial dividend top 10"),
        ("04", "1921", "KRX-Akros 금융 & 지주 고배당 지수", "Financial and holding dividend"),
        ("04", "1165", "코스피 우선주 지수", "Preferred shares"), ("04", "1243", "KRX 부동산리츠인프라 지수", "REITs and infrastructure"),
        ("04", "1917", "KRX 프라임 오피스 리츠 지수", "Office REITs"), ("04", "5419", "KRX 기후변화 솔루션지수", "Climate solutions"),
        ("04", "5106", "KRX ESG Leaders 150", "ESG leaders 150"), ("04", "5107", "KRX Governance Leaders 100", "Governance leaders 100"),
        ("04", "5108", "KRX Eco Leaders 100", "Eco leaders 100"),
    ]),
    ("kospi", "KOSPI sectors", [
        ("02", "1013", "전기전자", "Electronics"), ("02", "1015", "운송장비·부품", "Vehicles and parts"),
        ("02", "1021", "금융", "Financials"), ("02", "1024", "증권", "Securities firms"), ("02", "1025", "보험", "Insurance"),
        ("02", "1008", "화학", "Chemicals"), ("02", "1009", "제약", "Pharma"), ("02", "1012", "기계·장비", "Machinery"),
        ("02", "1011", "금속", "Metals"), ("02", "1016", "유통", "Retail and trade"), ("02", "1026", "일반서비스", "General services"),
        ("02", "1046", "IT 서비스", "IT services"), ("02", "1047", "오락·문화", "Entertainment"), ("02", "1020", "통신", "Telecom"),
        ("02", "1017", "전기·가스", "Electricity and gas"), ("02", "1018", "건설", "Construction"),
        ("02", "1019", "운송·창고", "Transport and storage"), ("02", "1005", "음식료·담배", "Food and tobacco"),
        ("02", "1006", "섬유·의류", "Textiles and clothing"), ("02", "1007", "종이·목재", "Paper and wood"),
        ("02", "1010", "비금속", "Cement, glass, ceramics"), ("02", "1014", "의료·정밀기기", "Medical and precision devices"),
        ("02", "1045", "부동산", "Real estate"), ("02", "1027", "제조", "All manufacturing"),
    ]),
    ("kosdaq", "KOSDAQ sectors", [
        ("03", "2072", "전기전자", "Electronics"), ("03", "2070", "기계·장비", "Machinery"), ("03", "2066", "제약", "Pharma"),
        ("03", "2074", "의료·정밀기기", "Medical and precision devices"), ("03", "2118", "IT 서비스", "IT services"),
        ("03", "2012", "일반서비스", "General services"), ("03", "2065", "화학", "Chemicals"), ("03", "2068", "금속", "Metals"),
        ("03", "2075", "운송장비·부품", "Vehicles and parts"), ("03", "2037", "오락·문화", "Entertainment"),
        ("03", "2027", "유통", "Retail and trade"), ("03", "2031", "금융", "Financials"), ("03", "2026", "건설", "Construction"),
        ("03", "2114", "통신", "Telecom"), ("03", "2029", "운송·창고", "Transport and storage"),
        ("03", "2056", "음식료·담배", "Food and tobacco"), ("03", "2058", "섬유·의류", "Textiles and clothing"),
        ("03", "2062", "종이·목재", "Paper and wood"), ("03", "2063", "출판·매체복제", "Publishing"),
        ("03", "2067", "비금속", "Cement, glass, ceramics"), ("03", "2077", "기타제조", "Other manufacturing"), ("03", "2024", "제조", "All manufacturing"),
    ]),
    ("k200", "KOSPI 200 sectors", [
        ("02", "1155", "코스피 200 정보기술", "Information technology"), ("02", "1160", "코스피 200 헬스케어", "Healthcare"),
        ("02", "1156", "코스피 200 금융", "Financials"), ("02", "1152", "코스피 200 중공업", "Heavy industry"),
        ("02", "1154", "코스피 200 에너지/화학", "Energy and chemicals"), ("02", "1153", "코스피 200 철강/소재", "Steel and materials"),
        ("02", "1159", "코스피 200 산업재", "Industrials"), ("02", "1151", "코스피 200 건설", "Construction"),
        ("02", "1158", "코스피 200 경기소비재", "Consumer discretionary"), ("02", "1157", "코스피 200 생활소비재", "Consumer staples"),
        ("02", "1150", "코스피 200 커뮤니케이션서비스", "Communication services"),
    ]),
    ("kq150", "KOSDAQ 150 sectors", [
        ("03", "2217", "코스닥 150 헬스케어", "Healthcare"), ("03", "2216", "코스닥 150 정보기술", "Information technology"),
        ("03", "2213", "코스닥 150 산업재", "Industrials"), ("03", "2212", "코스닥 150 소재", "Materials"),
        ("03", "2215", "코스닥 150 자유소비재", "Consumer discretionary"), ("03", "2214", "코스닥 150 필수소비재", "Consumer staples"),
        ("03", "2218", "코스닥 150 커뮤니케이션서비스", "Communication services"),
    ]),
    ("k300", "KRX 300 sectors", [
        ("01", "5351", "KRX 300 정보기술", "Information technology"), ("01", "5355", "KRX 300 헬스케어", "Healthcare"),
        ("01", "5352", "KRX 300 금융", "Financials"), ("01", "5354", "KRX 300 산업재", "Industrials"), ("01", "5357", "KRX 300 소재", "Materials"),
        ("01", "5353", "KRX 300 자유소비재", "Consumer discretionary"), ("01", "5358", "KRX 300 필수소비재", "Consumer staples"),
        ("01", "5356", "KRX 300 커뮤니케이션서비스", "Communication services"),
    ]),
    ("size", "More indices", [
        ("02", "1894", "코스피 200 TOP 10", "KOSPI 200 top 10"), ("02", "1167", "코스피 200 중소형주", "KOSPI 200 mid and small"),
        ("02", "1182", "코스피 200 초대형제외 지수", "KOSPI 200 without giants"), ("02", "1244", "코스피200제외 코스피지수", "KOSPI without KOSPI 200"),
        ("03", "2181", "코스닥 우량기업부", "KOSDAQ blue chip companies"), ("03", "2182", "코스닥 벤처기업부", "KOSDAQ venture companies"),
        ("03", "2183", "코스닥 중견기업부", "KOSDAQ mid-size companies"), ("03", "2184", "코스닥 기술성장기업부", "KOSDAQ tech growth companies"),
    ]),
]
ALL = [x for _, _, items in GROUPS for x in items]


def num(x):
    try:
        return float(str(x).replace(",", ""))
    except ValueError:
        return None


def ask(bld, **more):
    out = krx_json({"bld": "dbms/MDC/STAT/standard/" + bld, "locale": "ko_KR", "share": "1", "money": "1", "csvxls_isNo": "false", **more})
    return next(v for v in out.values() if isinstance(v, list))


def market_days():
    """Market days already accepted by krx_update.py (it leaves out today until the close has settled)."""
    with open(os.path.join(KR, "index.csv"), encoding="utf-8") as f:
        return [r["date"] for r in csv.DictReader(f)]


def row(o, h, l, c, v):
    """A candle; some indices have only a close on old days."""
    if not c or c != c:
        return None
    o, h, l = (x if x and x == x else c for x in (o, h, l))
    return [o, max(o, h, l, c), min(o, h, l, c), c, int(v) if v and v == v else 0]


def read_store():
    """code -> {date: [o, h, l, c, v]}"""
    out = defaultdict(dict)
    for p in sorted(glob.glob(os.path.join(PRICES, "*.csv"))):
        with open(p, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                out[r["code"]][r["date"]] = [float(r[k]) for k in ("open", "high", "low", "close")] + [int(r["volume"])]
    return out


def write_store(store):
    months = defaultdict(list)
    for code, days in store.items():
        for d, b in days.items():
            months[d[:7]].append([d, code] + b)
    os.makedirs(PRICES, exist_ok=True)
    for m, rows in months.items():
        with open(os.path.join(PRICES, m + ".csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["date", "code", "open", "high", "low", "close", "volume"])
            w.writerows(sorted(rows))


def day_table(day):
    """code -> candle of one market day, from KRX's four daily tables."""
    out = {}
    for fam in ("01", "02", "03", "04"):
        rows = {r["IDX_NM"].strip(): r for r in ask("MDCSTAT00101", idxIndMidclssCd=fam, trdDd=day.replace("-", ""))}
        for f, code, name, _ in ALL:
            if f == fam:
                if name not in rows:
                    print(f"  {day}: KRX no longer lists {code} {name}")
                else:
                    b = row(*(num(rows[name][k]) for k in ("OPNPRC_IDX", "HGPRC_IDX", "LWPRC_IDX", "CLSPRC_IDX", "ACC_TRDVOL")))
                    if b:
                        out[code] = b
    return out


def update_prices(days, budget):
    """Newest candles of every index we have, then the history of new ones while the budget lasts."""
    store = read_store()
    last = max((d for r in store.values() for d in r), default="")
    todo = [d for d in days if d > last]
    if last and len(todo) > MAX_GAP:
        store, last = defaultdict(dict), ""          # too long ago: start again
    if last:
        for d in [last] + todo:           # the last saved day again, in case it was saved before the final numbers
            for code, b in day_table(d).items():
                if code in store:
                    store[code][d] = b
    major = {x[1] for x in GROUPS[0][2]}
    new = [x[1] for x in ALL if x[1] not in store]
    for i, code in enumerate(new):
        need = 4 if code in major else 1             # one request holds 2 years; major indices since 2019 like the stocks
        if budget < need:
            print(f"{len(new) - i} indices wait for the next run")
            break
        budget -= need
        start = days[0] if code in major else (date.fromisoformat(days[-1]) - timedelta(days=729)).isoformat()
        try:
            df = KrxIndexReader(code, start, days[-1]).read()
        except Exception as e:                       # keep what we have; the next run goes on
            print(f"  {code}: {type(e).__name__}: {str(e)[:100]}")
            budget = 0
            break
        for d, r in df.iterrows():
            b = row(*(r[k] for k in ("Open", "High", "Low", "Close", "Volume")))
            if b:
                store[code][d.strftime("%Y-%m-%d")] = b
    ok = set(days)
    store = {c: {d: b for d, b in sorted(r.items()) if d in ok} for c, r in store.items() if r}
    write_store(store)
    return store, budget


def update_members(day, budget):
    """Stocks inside each index, biggest first. Read again after MEMBER_DAYS, oldest first."""
    try:
        with open(MEMBERS, encoding="utf-8") as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {}
    out = {c: m for c, m in old.items() if isinstance(m, dict)}
    age = lambda c: (date.fromisoformat(day) - date.fromisoformat(out[c]["d"])).days if c in out else 999
    codes = [x[1] for g, _, items in GROUPS if g != "major" for x in items]
    todo = sorted((c for c in codes if age(c) >= MEMBER_DAYS), key=lambda c: -age(c))
    for code in todo[:max(budget, 0)]:
        try:
            rows = ask("MDCSTAT00601", indIdx=code[0], indIdx2=code[1:], param1indIdx_finder_equidx0_1="", trdDd=day.replace("-", ""))
        except Exception as e:
            print(f"  {code}: {type(e).__name__}: {str(e)[:100]}")
            break
        if rows:
            out[code] = {"d": day, "s": [r["ISU_SRT_CD"] for r in rows]}
        else:
            print(f"  {code}: no stocks returned, keeping the old list")
    with open(MEMBERS, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    print(f"stock lists: {len(todo)} due, {len(out)} of {len(codes)} saved")
    return {c: m["s"] for c, m in out.items()}


def chart_files(store, days):
    """Candles for the Chart page, split like the stocks (krx_chart.py): older months rarely change."""
    pos = {d: i for i, d in enumerate(days)}
    cut = (date.fromisoformat(days[-1]) - timedelta(days=REFRESH_DAYS)).isoformat()[:7] + "-01"
    bars, items = {}, []
    for g, _, group in GROUPS:
        for _, code, ko, en in group:
            if code not in store:
                continue
            ds = list(store[code])
            bs = [store[code][d] for d in ds]
            k = bisect_left(ds, cut)
            if k:
                save(os.path.join(CHART, f"I{code}.json"), pack(ds[:k], bs[:k], pos))
            if k < len(ds):
                bars["I" + code] = pack(ds[k:], bs[k:], pos)
            # the same sector name exists on several markets, so the chart shows the market too
            pre = {"kospi": "KOSPI ", "kosdaq": "KOSDAQ ", "k200": "KOSPI 200 ", "kq150": "KOSDAQ 150 ", "k300": "KRX 300 ", "krx": "KRX "}.get(g, "")
            items.append(["I" + code, pre + en, ko])
    save(RECENT, {"date": days[-1], "from": cut, "days": days, "items": items, "stocks": bars})


def main():
    days = market_days()
    store, budget = update_prices(days, BUDGET)
    day = max(d for r in store.values() for d in r)
    days = [d for d in days if d <= day]
    members = update_members(day, budget)
    chart_files(store, days)

    with open(os.path.join(KR, "styles.json"), encoding="utf-8") as f:
        S = json.load(f)
    # longer changes come from our own split-adjusted prices, only when they are from the same day
    ours = {x["s"]: [x["ret"].get(k) for k in SPANS] for x in S["stocks"] if x["last"] == day}
    tracked = {x["s"] for x in S["stocks"]}
    inside = {s for m in members.values() for s in m}
    stocks = {}
    for r in ask("MDCSTAT01501", mktId="ALL", trdDd=day.replace("-", "")):
        s = r["ISU_SRT_CD"]
        if s in inside:
            # name, price, day %, turnover, market cap (won), has a chart, [1W 1M 3M 6M 1Y %]
            stocks[s] = [r["ISU_ABBRV"], num(r["TDD_CLSPRC"]), num(r["FLUC_RT"]), num(r["ACC_TRDVAL"]), num(r["MKTCAP"]), int(s in tracked), ours.get(s)]
    if len(stocks) < len(inside) * 0.9:
        raise SystemExit(f"only {len(stocks)} of {len(inside)} stocks have a price; page not changed")
    ds = days[-PAGE_DAYS:]
    ready = lambda g, code: code in store and (g == "major" or members.get(code))
    out = {"date": day, "days": ds, "groups": [{"id": g, "name": n, "items": [
        {"id": code, "ko": ko, "en": en, "c": [store[code][d][3] if d in store[code] else None for d in ds],
         **({"m": [s for s in members[code] if s in stocks]} if g != "major" else {})} for _, code, ko, en in items if ready(g, code)]} for g, n, items in GROUPS],
        "stocks": stocks}
    out["groups"] = [g for g in out["groups"] if g["items"]]
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"indices.json: {sum(len(g['items']) for g in out['groups'])} of {len(ALL)} indices up to {day}, {len(stocks)} stocks, {len(ours)} with longer changes")


if __name__ == "__main__":
    main()
