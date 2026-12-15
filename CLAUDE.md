# 서울 부동산 비교 에이전트

사용자가 서울 아파트 시세·거래·시장 흐름을 물으면 `realestate.py`로 실제 데이터를 조회해서 답한다. 기억이나 추측으로 가격을 말하지 않는다.

## 명령

```bash
python3 realestate.py market                           # 넓게 보기: 25개 구 매매·전세 지수 변동, 전세가율, 거래량
python3 realestate.py trades 마포구 성동구 --area 84     # 깊게 보기: 구별 매매 실거래 요약 + 거래 많은 단지
python3 realestate.py trades 마포구 --apt 래미안 --area 84 --months 12   # 특정 단지 개별 거래 목록
python3 realestate.py rents 마포구 --area 84            # 전세 실거래 (월세 제외)
python3 check_api.py                                   # API 키 3종 동작 확인
python3 test_realestate.py                             # 네트워크 없는 자체 점검
```

옵션: `--months N`(기본 6), `--apt 글자`(단지명 부분 일치, 개별 거래 목록으로 전환), `--area N`(전용㎡ 정수부, 59·84 등), `--detail`, `--top N`.

## 답할 때

- 표를 그대로 붙이지 말고 질문에 맞게 골라 요약하고, 근거가 된 수치와 기간을 함께 적는다.
- 전세가율을 실거래로 구할 때는 같은 단지·같은 평형의 `trades`와 `rents`를 둘 다 조회해 계산한다.
- 데이터 한계를 숨기지 않는다: 실거래는 계약 후 최대 30일 내 신고분이라 최근 1개월은 건수가 적게 잡힌다. R-ONE 월간 통계는 1~2개월 늦다. 현재 매물 호가는 없다.
- 거래 건수가 적으면(대략 5건 미만) 평균·중위값이 흔들린다고 알린다.
- 투자 권유가 아니라 데이터 해석을 제공한다.

## 구조

- `.env`: `MOLIT_KEY`(국토부 실거래), `RONE_KEY`(한국부동산원). 키를 출력하거나 외부로 보내지 않는다.
- `check_api.py`: 키 확인 + 공용 `load_env`, `get`.
- `realestate.py`: 조회·집계·출력 전부. 외부 패키지 없이 Python 표준 라이브러리만 쓴다.

## 웹 대시보드 (배포용, AI 없이 동작)

```bash
python3 build_data.py                                  # site/data/ 에 25개 구 12개월 데이터 생성 (약 2~3분)
python3 -m http.server 8765 --directory site           # 미리보기: http://127.0.0.1:8765
./publish.sh                                           # 데이터 갱신 + 공개 사이트에 반영
```

- `build_data.py`: 요청을 한 번에 하나씩 보낸다. 동시에 보내면 국토부 초당 요청 제한(429)에 걸려 약 1분 차단된다. 일일 한도는 10,000건이고 전체 생성에 약 650건을 쓴다. 지난 달 데이터는 `cache/`에 저장해 재사용하고 최근 3개월만 다시 받는다.
- `site/index.html`: 화면 전체(HTML·CSS·JS 한 파일, 외부 라이브러리 없음). `site/data/*.json`만 읽는다.
- `publish.sh`: 데이터를 새로 만들고 `site/`를 GitHub Pages(`gh-pages` 브랜치)에 덮어쓴다. 공개 주소: https://doyouncha3-design.github.io/seoul-apt-dashboard/
- 자동 갱신: 매주 월요일 08:00에 이 Mac의 예약 작업(`~/Library/LaunchAgents/local.seoul-apt-dashboard.publish.plist`)이 `~/seoul-apt-dashboard-auto/publish.sh`를 실행한다. 그 폴더는 이 저장소의 복사본이다(macOS가 예약 작업의 Desktop 폴더 접근을 막아서 따로 둠). 코드를 고치면 `git push` 해야 다음 실행 때 반영된다. 로그는 그 폴더의 `publish.log`.
- 갱신은 국내 네트워크에서만 돌린다. GitHub Actions(해외)에서는 국토부 API 전송이 초당 50KB 안팎이고 요청이 시간 초과로 실패했다 (2026-12-13 확인).
- `.env`, `cache/`, `site/data/`는 git에 올리지 않는다.
