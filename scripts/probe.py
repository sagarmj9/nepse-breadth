import json
from FinanceDataReader.krx._http import krx_json
from FinanceDataReader.krx.data import KrxIndexReader
o = krx_json({"bld": "dbms/MDC/STAT/standard/MDCSTAT01501", "locale": "ko_KR", "mktId": "ALL", "trdDd": "20261224", "share": "1", "money": "1", "csvxls_isNo": "false"})
k = [x for x in o if isinstance(o[x], list)][0]; print(k, len(o[k]), json.dumps(o[k][:2], ensure_ascii=False))
for d in ("20261225", "20261228"):
    o = krx_json({"bld": "dbms/MDC/STAT/standard/MDCSTAT01501", "locale": "ko_KR", "mktId": "ALL", "trdDd": d, "share": "1", "money": "1", "csvxls_isNo": "false"}); print(d, len(o[k]), o[k][0]["TDD_CLSPRC"])
for c in ("1001", "2001"):
    print(KrxIndexReader(c, "2026-11-20").read()["Close"].to_string())
