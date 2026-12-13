"""네트워크 없이 도는 최소 확인. 실행: python3 test_realestate.py"""
from datetime import date

from realestate import change, recent_months, resolve_gu, to_row

assert recent_months(3, date(2026, 1, 15)) == ["202511", "202512", "202601"]
assert resolve_gu("마포") == resolve_gu("마포구") == "마포구"

item = {"aptNm": "테스트", "umdNm": "상암동", "excluUseAr": "84.9", "dealAmount": "140,500",
        "dealYear": "2026", "dealMonth": "3", "dealDay": "5", "floor": "4", "cdealType": ""}
row = to_row("trades", "마포구", item)
assert (row["price"], row["date"], int(row["area"])) == (140500, "2026-03-05", 84)
assert to_row("trades", "마포구", {**item, "cdealType": "O"}) is None  # 해제 거래 제외

rent = {**item, "deposit": "70,000", "monthlyRent": "0"}
assert to_row("rents", "마포구", rent)["price"] == 70000
assert to_row("rents", "마포구", {**rent, "monthlyRent": "150"}) is None  # 월세 제외

assert round(change({"202601": 100, "202602": 101, "202603": 103}, 2), 2) == 3.0
assert change({"202601": 100}, 1) is None
print("OK")
