"""서울 아파트 실거래·시장 통계 조회 도구. 사용 예시는 CLAUDE.md 참고.

  python3 realestate.py market                         # 25개 구 한눈에 (넓게 보기)
  python3 realestate.py trades 마포구 성동구 --area 84   # 매매 실거래 비교 (깊게 보기)
  python3 realestate.py rents 마포구 --apt 래미안        # 전세 실거래
"""
import argparse
import json
import statistics
import urllib.error
import urllib.parse
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date, timedelta

from check_api import RENT_URL, TRADE_URL, get, load_env

GU = {
    "종로구": "11110", "중구": "11140", "용산구": "11170", "성동구": "11200", "광진구": "11215",
    "동대문구": "11230", "중랑구": "11260", "성북구": "11290", "강북구": "11305", "도봉구": "11320",
    "노원구": "11350", "은평구": "11380", "서대문구": "11410", "마포구": "11440", "양천구": "11470",
    "강서구": "11500", "구로구": "11530", "금천구": "11545", "영등포구": "11560", "동작구": "11590",
    "관악구": "11620", "서초구": "11650", "강남구": "11680", "송파구": "11710", "강동구": "11740",
}
RONE_DATA = "https://www.reb.or.kr/r-one/openapi/SttsApiTblData.do"
T_SALE_WK, T_JEONSE_WK = "T244183132827305", "T247713133046872"  # (주) 매매/전세가격지수
T_RATIO_MM, T_VOLUME_MM = "A_2024_00072", "A_2024_00554"  # (월) 전세가율, 매매거래량


def resolve_gu(name):
    name = name if name in GU else name + "구"
    if name not in GU:
        raise SystemExit(f"'{name}' 은(는) 서울의 구가 아닙니다. 가능한 값: {', '.join(GU)}")
    return name


def recent_months(n, today=None):
    """이번 달 포함 최근 n개월의 YYYYMM 목록 (오래된 순)."""
    today = today or date.today()
    y, m, out = today.year, today.month, []
    for _ in range(n):
        out.append(f"{y}{m:02d}")
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return out[::-1]


def eok(manwon):
    return f"{manwon / 10000:.2f}억"


# ---------- 국토부 실거래 ----------

def fetch_items(url, key, code, ym):
    out, page = [], 1
    while True:
        body = get(url, {"serviceKey": key, "LAWD_CD": code, "DEAL_YMD": ym,
                         "pageNo": page, "numOfRows": 1000})
        items = [{c.tag: (c.text or "").strip() for c in it} for it in ET.fromstring(body).iter("item")]
        out += items
        if len(items) < 1000:
            return out
        page += 1


def to_row(kind, gu, it):
    """API 항목 하나를 공통 형태로. 제외 대상(해제된 매매, 월세)은 None."""
    if kind == "trades":
        if it.get("cdealType"):  # 계약 해제된 거래
            return None
        price = it["dealAmount"]
    else:
        if it.get("monthlyRent", "0") not in ("", "0"):  # 월세 제외, 전세만
            return None
        price = it["deposit"]
    return {
        "gu": gu, "apt": it["aptNm"], "dong": it.get("umdNm", ""),
        "area": float(it["excluUseAr"]), "price": int(price.replace(",", "")),
        "date": f"{it['dealYear']}-{int(it['dealMonth']):02d}-{int(it['dealDay']):02d}",
        "floor": it.get("floor", ""),
    }


def load_deals(kind, gus, months, apt=None, area=None):
    # ponytail: 캐시 없이 매번 호출 (구×월 1회씩). 느려지거나 일일 한도에 걸리면 지난달 치를 파일에 저장.
    key = urllib.parse.unquote(load_env()["MOLIT_KEY"])
    url = TRADE_URL if kind == "trades" else RENT_URL
    rows = []
    for gu in gus:
        for ym in recent_months(months):
            try:
                items = fetch_items(url, key, GU[gu], ym)
            except urllib.error.HTTPError as e:
                if e.code != 403:
                    raise
                raise SystemExit(f"{'매매' if kind == 'trades' else '전월세'} API가 403으로 거절됐습니다. "
                                 "data.go.kr에서 해당 API 활용신청이 승인됐는지 확인하세요 (승인 후 반영까지 1~2시간).")
            for it in items:
                row = to_row(kind, gu, it)
                if row and (not apt or apt in row["apt"]) and (area is None or int(row["area"]) == area):
                    rows.append(row)
    return rows


def print_deals(kind, gus, rows, months, detail, top):
    label = "매매" if kind == "trades" else "전세"
    print(f"## {label} 실거래 (최근 {months}개월, 신고 기준, 금액은 {'매매가' if kind == 'trades' else '보증금'})\n")
    print("| 구 | 건수 | 중위 | 평균 | 최저 | 최고 |\n|---|---|---|---|---|---|")
    for gu in gus:
        p = [r["price"] for r in rows if r["gu"] == gu]
        if p:
            print(f"| {gu} | {len(p)} | {eok(statistics.median(p))} | {eok(statistics.mean(p))} | {eok(min(p))} | {eok(max(p))} |")
        else:
            print(f"| {gu} | 0 | - | - | - | - |")
    if detail:
        print("\n| 계약일 | 구 | 동 | 단지 | 전용㎡ | 층 | 금액 |\n|---|---|---|---|---|---|---|")
        for r in sorted(rows, key=lambda r: r["date"], reverse=True)[:top]:
            print(f"| {r['date']} | {r['gu']} | {r['dong']} | {r['apt']} | {r['area']:.1f} | {r['floor']} | {eok(r['price'])} |")
        return
    groups = defaultdict(list)
    for r in rows:
        groups[(r["gu"], r["dong"], r["apt"], int(r["area"]))].append(r)
    print(f"\n거래 많은 단지·평형 상위 {top}개\n")
    print("| 구 | 동 | 단지 | 전용㎡ | 건수 | 평균 | 최저 | 최고 | 최근 거래 |\n|---|---|---|---|---|---|---|---|---|")
    for (gu, dong, apt, a), g in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:top]:
        p = [r["price"] for r in g]
        last = max(g, key=lambda r: r["date"])
        print(f"| {gu} | {dong} | {apt} | {a} | {len(g)} | {eok(statistics.mean(p))} | {eok(min(p))} | {eok(max(p))} "
              f"| {last['date']} {eok(last['price'])} ({last['floor']}층) |")


# ---------- R-ONE 통계 ----------

def rone(key, table, cycle, start, item=None):
    """서울 전체와 25개 구의 {지역: {시점: 값}}."""
    out, page = defaultdict(dict), 1
    while True:
        d = json.loads(get(RONE_DATA, {"KEY": key, "Type": "json", "STATBL_ID": table, "DTACYCLE_CD": cycle,
                                       "START_WRTTIME": start, "pIndex": page, "pSize": 1000}))
        if "SttsApiTblData" not in d:
            if page == 1:
                raise SystemExit(f"R-ONE 조회 실패 ({table}): {json.dumps(d, ensure_ascii=False)[:300]}")
            return out
        rows = d["SttsApiTblData"][1]["row"]
        for r in rows:
            name = r["CLS_FULLNM"].split(">")[-1]
            if r["CLS_FULLNM"].startswith("서울") and (name in GU or name == "서울") and item in (None, r["ITM_NM"]):
                out[name][r["WRTTIME_IDTFR_ID"]] = r["DTA_VAL"]
        if len(rows) < 1000:
            return out
        page += 1


def change(series, back):
    """최신값이 back 시점 전보다 몇 % 변했는지. 자료가 모자라면 None."""
    periods = sorted(series)
    if len(periods) <= back:
        return None
    return (series[periods[-1]] / series[periods[-1 - back]] - 1) * 100


def pct(v):
    return "-" if v is None else f"{v:+.2f}%"


def market_data():
    """25개 구 + 서울의 시장 지표. 대시보드와 CLI가 같이 쓴다."""
    key = load_env()["RONE_KEY"]
    iso = (date.today() - timedelta(weeks=8)).isocalendar()
    wk_start, mm_start = f"{iso[0]}{iso[1]:02d}", recent_months(5)[0]
    sale = rone(key, T_SALE_WK, "WK", wk_start)
    jeonse = rone(key, T_JEONSE_WK, "WK", wk_start)
    ratio = rone(key, T_RATIO_MM, "MM", mm_start)
    volume = rone(key, T_VOLUME_MM, "MM", mm_start, item="동(호)수")
    rows = [{"gu": g, "sale1": change(sale[g], 1), "sale4": change(sale[g], 4), "jeonse4": change(jeonse[g], 4),
             "ratio": ratio[g][max(ratio[g])], "vol": volume[g][max(volume[g])], "vol_chg": change(volume[g], 1)}
            for g in ["서울"] + list(GU)]
    return {"week": max(sale["서울"]), "ratio_month": max(ratio["서울"]), "vol_month": max(volume["서울"]), "rows": rows}


def print_market():
    m = market_data()
    print(f"## 서울 아파트 시장 한눈에 (한국부동산원, 주간 지수 최신 주차 {m['week']}, "
          f"전세가율 {m['ratio_month']}, 거래량 {m['vol_month']})\n")
    print(f"| 구 | 매매 1주 | 매매 4주 | 전세 4주 | 전세가율 | {m['vol_month'][4:]}월 매매거래 | 전월比 |\n|---|---|---|---|---|---|---|")
    for r in [m["rows"][0]] + sorted(m["rows"][1:], key=lambda r: -(r["sale4"] or 0)):
        print(f"| {r['gu']} | {pct(r['sale1'])} | {pct(r['sale4'])} | {pct(r['jeonse4'])} "
              f"| {r['ratio']:.1f}% | {r['vol']:,.0f}건 | {pct(r['vol_chg'])} |")
    print("\n구는 매매 4주 변동률이 높은 순입니다.")


def main():
    ap = argparse.ArgumentParser(description="서울 아파트 실거래·시장 통계")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("market", help="25개 구 가격지수·전세가율·거래량")
    for name, help_ in [("trades", "매매 실거래"), ("rents", "전세 실거래")]:
        p = sub.add_parser(name, help=help_)
        p.add_argument("gu", nargs="+", help="구 이름 (여러 개 가능)")
        p.add_argument("--months", type=int, default=6, help="최근 몇 개월 (기본 6)")
        p.add_argument("--apt", help="단지명에 포함된 글자")
        p.add_argument("--area", type=int, help="전용면적 ㎡ 정수 부분 (예: 84, 59)")
        p.add_argument("--detail", action="store_true", help="단지별 요약 대신 개별 거래 목록")
        p.add_argument("--top", type=int, default=30, help="표에 보여줄 줄 수 (기본 30)")
    a = ap.parse_args()
    if a.cmd == "market":
        print_market()
    else:
        gus = [resolve_gu(g) for g in a.gu]
        rows = load_deals(a.cmd, gus, a.months, a.apt, a.area)
        print_deals(a.cmd, gus, rows, a.months, a.detail or bool(a.apt), a.top)


if __name__ == "__main__":
    main()
