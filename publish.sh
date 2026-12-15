#!/bin/bash
# 데이터를 새로 만들어 공개 사이트(GitHub Pages의 gh-pages 브랜치)에 올린다.
# 국내 네트워크에서 실행할 것: 해외 서버에서는 국토부 API 전송이 초당 50KB 안팎으로 느리고 결국 시간 초과가 난다.
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
cd "$root"
git pull -q --ff-only || true  # 예약 실행용 복사본이 최신 코드를 따라가게
python3 build_data.py
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cp -R site/. "$tmp"/
touch "$tmp/.nojekyll"
cd "$tmp"
git init -q -b gh-pages
git add -A
# 매번 기록 없는 커밋 하나로 덮어쓴다: 하루 6MB씩 저장소 기록이 불어나지 않게
git -c user.name="$(git -C "$root" config user.name)" -c user.email="$(git -C "$root" config user.email)" \
  commit -q -m "데이터 갱신 $(date +%F)"
git push -q -f "$(git -C "$root" remote get-url origin)" gh-pages
echo "공개 완료: $(date '+%F %T')"
