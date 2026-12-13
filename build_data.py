"""대시보드용 데이터를 site/data/ 아래 JSON으로 만든다. 실행: python3 build_data.py

하루 한 번 돌리는 용도. 방문자는 이 결과 파일만 읽으므로 API 키가 웹에 노출되지 않는다.
"""
import json
import os
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

from check_api import RENT_URL, TRADE_URL, load_env
from realestate import GU, fetch_items, market_data, recent_months, to_row

ROOT = Path(__file__).parent
OUT, CACHE = ROOT / "site" / "data", ROOT / "cache"
MONTHS = 12
REFRESH = 3  # 최근 3개월은 늦은 신고·계약 해제가 반영되도록 매번 다시 받는다
# 동시에 보낼 요청 수. 국내에서는 1로 둔다: 응답이 빨라 여러 개를 동시에 보내면 초당 요청 제한(429)에 걸려 1분간 차단된다.
# 해외 서버(GitHub)에서는 전송이 초당 50KB 안팎으로 느려서 4개를 동시에 받아도 제한에 닿지 않는다.
WORKERS = int(os.environ.get("WORKERS", "1"))


def month_rows(kind, gu, ym, fresh, key):
    """한 구·한 달 치 거래. 지난 달들은 cache/ 에 있으면 그대로 쓴다 (없으면 받아온다)."""
    f = CACHE / f"{kind}_{GU[gu]}_{ym}.json"
    if not fresh and f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    for attempt in range(5):
        try:
            items = fetch_items(TRADE_URL if kind == "trades" else RENT_URL, key, GU[gu], ym)
            break
        except Exception:
            if attempt == 4:  # 다섯 번 실패하면 중단: 빠진 데이터로 사이트를 덮어쓰지 않는다
                raise
            time.sleep(60)  # 초당 요청 제한(429)에 걸리면 약 1분간 막힌다
    rows = [r for r in (to_row(kind, gu, it) for it in items) if r]
    f.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(exist_ok=True)
    key = urllib.parse.unquote(load_env()["MOLIT_KEY"])
    months = recent_months(MONTHS)
    tasks = [(kind, gu, ym) for kind in ("trades", "rents") for gu in GU for ym in months]
    results, started = [], time.time()
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for i, rows in enumerate(pool.map(lambda t: month_rows(*t, t[2] in months[-REFRESH:], key), tasks), 1):
            results.append(rows)
            if i % 25 == 0 or i == len(tasks):  # 자동 실행 로그에서 어디까지 갔는지 보려고
                print(f"[{time.time() - started:5.0f}초] {i}/{len(tasks)}", flush=True)

    by_gu = {gu: {"trades": [], "rents": []} for gu in GU}
    for (kind, gu, _), rows in zip(tasks, results):
        by_gu[gu][kind] += rows
    for gu, kinds in by_gu.items():
        apts, out = {}, {"gu": gu, "apts": [], "trades": [], "rents": []}
        for kind, rows in kinds.items():
            for r in rows:
                idx = apts.setdefault((r["apt"], r["dong"]), len(apts))
                out[kind].append([idx, round(r["area"], 2), r["price"], r["date"], r["floor"]])
        out["apts"] = [list(k) for k in apts]
        (OUT / f"{GU[gu]}.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"{gu}: 매매 {len(out['trades']):,}건, 전세 {len(out['rents']):,}건")

    market = market_data()
    market["updated"] = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M")
    market["months"] = months
    market["codes"] = GU
    (OUT / "market.json").write_text(json.dumps(market, ensure_ascii=False), encoding="utf-8")
    print("완료:", OUT)


if __name__ == "__main__":
    main()
