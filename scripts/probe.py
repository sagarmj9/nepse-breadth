import json, traceback
import FinanceDataReader as fdr
from FinanceDataReader.krx._http import krx_json
def t(name, f):
    print("=====", name)
    try: print(f())
    except Exception as e: print("FAILED", type(e).__name__, str(e)[:300])
def lst():
    d = fdr.SnapDataReader("KRX/INDEX/LIST"); return "\n".join("|".join(map(str, r)) for r in d.values)
t("list", lst)
for m in ("01", "02", "03", "04"):
    def day(m=m):
        o = krx_json({"bld": "dbms/MDC/STAT/standard/MDCSTAT00101", "locale": "ko_KR", "idxIndMidclssCd": m, "trdDd": "20261224", "share": "1", "money": "1", "csvxls_isNo": "false"})
        k = [x for x in o if isinstance(o[x], list)][0]; r = o[k]
        return str(len(r)) + " " + json.dumps(r[0], ensure_ascii=False) + "\n" + "\n".join(x.get("IDX_NM", "?") + " " + str(x.get("CLSPRC_IDX")) for x in r)
    t("day " + m, day)
for c in ("1028", "2203", "5042", "5300", "1005", "1013", "2024"):
    t("hist " + c, lambda: fdr.DataReader("KRX:" + c, "2026-12-15").iloc[:, :5].tail(2) if False else __import__("FinanceDataReader.krx.data", fromlist=["x"]).KrxIndexReader(c, "2026-12-15").read().tail(2).to_string())
for c in ("1005", "1013", "1028", "2024"):
    t("members " + c, lambda: (lambda d: str(len(d)) + "\n" + d.head(3).to_string())(fdr.SnapDataReader("KRX/INDEX/STOCK/" + c)))
