"""
Files for the Korea Indices page (kr/indices.html). Runs after krx_update.py and krx_chart.py.

Source: KRX's own statistics (data.krx.co.kr), read with FinanceDataReader's polite reader (one request at a time).
KRX blocks an address that asks for too much, so a normal day needs only a few requests: 4 index tables a day and
1 stock table. The list of stocks inside each index is read again once a week.

  data/kr/index_closes.csv     one row a day, one column per index code (about 2 years at the start, grows every day)
  data/kr/index_members.json   the stocks inside each sector
  data/kr/indices.json         what the page reads
"""
import csv
import json
import os
from datetime import date, timedelta

from FinanceDataReader.krx._http import krx_json
from FinanceDataReader.krx.data import KrxIndexReader

KR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "kr")
CLOSES = os.path.join(KR, "index_closes.csv")
MEMBERS = os.path.join(KR, "index_members.json")
OUT = os.path.join(KR, "indices.json")
MEMBER_DAYS = 7         # read the stocks inside each sector again after this many days
MAX_GAP = 15            # more missing days than this: read each index's history instead of the daily tables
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
        ("02", "1045", "부동산", "Real estate"),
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
        ("03", "2067", "비금속", "Cement, glass, ceramics"), ("03", "2077", "기타제조", "Other manufacturing"),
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


def read_closes():
    try:
        with open(CLOSES, encoding="utf-8") as f:
            return {r.pop("date"): {k: float(v) for k, v in r.items() if v} for r in csv.DictReader(f)}
    except OSError:
        return {}


def day_table(day):
    """code -> close for one market day, from KRX's four daily tables."""
    out = {}
    for fam in ("01", "02", "03", "04"):
        rows = {r["IDX_NM"].strip(): num(r["CLSPRC_IDX"]) for r in ask("MDCSTAT00101", idxIndMidclssCd=fam, trdDd=day.replace("-", ""))}
        for f, code, name, _ in ALL:
            if f == fam:
                if name not in rows:
                    print(f"  {day}: KRX no longer lists {code} {name}")
                elif rows[name]:
                    out[code] = rows[name]
    return out


def update_closes(days):
    closes = read_closes()
    have = {c for r in closes.values() for c in r}
    last = max(closes, default="")
    todo = [d for d in days if d > last]
    whole = [x[1] for x in ALL if x[1] not in have or len(todo) > MAX_GAP]
    if whole:
        start = (date.fromisoformat(days[-1]) - timedelta(days=729)).isoformat()     # one request holds 2 years
        print(f"history of {len(whole)} indices from {start}")
        for code in whole:
            for d, r in KrxIndexReader(code, start, days[-1]).read().iterrows():
                c, d = num(r["Close"]), d.strftime("%Y-%m-%d")
                if c == c and c:
                    closes.setdefault(d, {})[code] = c
    if last and len(todo) <= MAX_GAP:
        for d in [last] + todo:           # the last saved day again, in case it was saved before the final numbers
            closes.setdefault(d, {}).update(day_table(d))
    closes = {d: closes[d] for d in sorted(closes) if d <= days[-1] and closes[d]}
    codes = [x[1] for x in ALL]
    with open(CLOSES, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["date"] + codes)
        w.writerows([d] + [r.get(c, "") for c in codes] for d, r in closes.items())
    return closes


def update_members(day):
    """Stocks inside each sector, biggest first."""
    try:
        with open(MEMBERS, encoding="utf-8") as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {"date": "2000-01-01", "members": {}}
    sectors = [x[1] for g, _, items in GROUPS if g != "major" for x in items]
    fresh = (date.fromisoformat(day) - date.fromisoformat(old["date"])).days < MEMBER_DAYS
    todo = [c for c in sectors if not (fresh and old["members"].get(c))]
    if not todo:
        return old["members"]
    out = dict(old["members"])
    for code in todo:
        rows = ask("MDCSTAT00601", indIdx=code[0], indIdx2=code[1:], param1indIdx_finder_equidx0_1="", trdDd=day.replace("-", ""))
        if rows:
            out[code] = [r["ISU_SRT_CD"] for r in rows]
        else:
            print(f"  {code}: no stocks returned, keeping the old list")
    with open(MEMBERS, "w", encoding="utf-8") as f:
        json.dump({"date": day, "members": out}, f, separators=(",", ":"))
    print(f"stocks inside {len(todo)} sectors read again")
    return out


def main():
    days = market_days()
    closes = update_closes(days)
    day = max(closes)
    members = update_members(day)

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
    ds = sorted(closes)
    out = {"date": day, "days": ds, "groups": [{"id": g, "name": n, "items": [
        {"id": code, "ko": ko, "en": en, "c": [closes[d].get(code) for d in ds],
         **({"m": [s for s in members.get(code, []) if s in stocks]} if g != "major" else {})} for _, code, ko, en in items]} for g, n, items in GROUPS],
        "stocks": stocks}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"indices.json: {len(ALL)} indices up to {day}, {len(stocks)} stocks, {len(ours)} with longer changes")


if __name__ == "__main__":
    main()
