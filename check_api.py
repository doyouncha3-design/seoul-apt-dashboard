"""1단계: API 키 3종이 동작하는지 확인한다. 실행: python3 check_api.py"""
import json
import os
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

MOLIT = "https://apis.data.go.kr/1613000"
TRADE_URL = f"{MOLIT}/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev"
RENT_URL = f"{MOLIT}/RTMSDataSvcAptRent/getRTMSDataSvcAptRent"
RONE_URL = "https://www.reb.or.kr/r-one/openapi/SttsApiTbl.do"


def load_env():
    """.env 파일을 읽고, 같은 이름의 환경변수가 있으면 그 값을 우선한다 (자동 갱신 서버용)."""
    env, path = {}, Path(__file__).parent / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    for k in ("MOLIT_KEY", "RONE_KEY"):
        if os.environ.get(k):
            env[k] = os.environ[k]
    return env


def get(url, params):
    full = url + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(full, timeout=20) as r:
        return r.read().decode("utf-8")


def check_molit(name, url, key, fields):
    # 포털이 주는 Encoding 키(%2B 등 포함)도 받도록 먼저 풀어준다
    key = urllib.parse.unquote(key)
    last_month = (date.today().replace(day=1) - timedelta(days=1)).strftime("%Y%m")
    body = get(url, {"serviceKey": key, "LAWD_CD": "11680", "DEAL_YMD": last_month,
                     "pageNo": 1, "numOfRows": 3})
    items = ET.fromstring(body).findall(".//item")
    if not items:
        raise RuntimeError("거래 데이터가 없습니다. 응답: " + body[:300])
    first = {f: (items[0].findtext(f) or "").strip() for f in fields}
    print(f"✅ {name}: 성공 (강남구 {last_month} 예시: {first})")


def check_rone(key):
    data = json.loads(get(RONE_URL, {"KEY": key, "Type": "json", "pIndex": 1, "pSize": 3}))
    if "SttsApiTbl" not in data:
        raise RuntimeError("응답: " + json.dumps(data, ensure_ascii=False)[:300])
    rows = data["SttsApiTbl"][1]["row"]
    print(f"✅ R-ONE 통계: 성공 (예시 통계표: {rows[0].get('STATBL_NM')})")


def main():
    env = load_env()
    checks = [
        ("국토부 매매 실거래", "MOLIT_KEY",
         lambda k: check_molit("국토부 매매 실거래", TRADE_URL, k, ["aptNm", "excluUseAr", "dealAmount"])),
        ("국토부 전월세 실거래", "MOLIT_KEY",
         lambda k: check_molit("국토부 전월세 실거래", RENT_URL, k, ["aptNm", "deposit", "monthlyRent"])),
        ("R-ONE 통계", "RONE_KEY", check_rone),
    ]
    for name, key_name, fn in checks:
        key = env.get(key_name, "")
        if not key:
            print(f"⬜ {name}: .env 파일에 {key_name} 가 비어 있습니다")
            continue
        try:
            fn(key)
        except Exception as e:  # 키 오류, 미승인, 네트워크 문제 모두 여기서 보여준다
            print(f"❌ {name}: 실패 → {e}")


if __name__ == "__main__":
    main()
