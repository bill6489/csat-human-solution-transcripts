#!/usr/bin/env bash
# 전체 자율 구동: 경계 확정 → 문항별 작성/검증 루프 → 영상 1개마다 로컬 커밋. 중단돼도 재실행하면 이어서 한다.
cd "$(dirname "$0")/.." || exit 1
LIST="${*:-2026/eohfficial 2026/kim_donghwan 2025/eohfficial 2025/kim_donghwan 2024/eohfficial 2024/kim_donghwan 2023/eohfficial 2023/kim_jaeyeon 2027/eohfficial 2027/durundurun}"
for v in $LIST; do y=${v%/*}; l=${v#*/}
  [ -f metadata/exams/${y}_common.json ] || { echo "$v: 기출 정본 없음, 건너뜀"; continue; }
  [ -f transcripts/$v/meta.json ] || python3 harness/segment.py $y $l || { echo "$v: 경계 실패"; continue; }
  [ "$(ls transcripts/$v/q*.md 2>/dev/null | wc -l)" = 22 ] || python3 harness/run.py $y $l
  n=$(ls transcripts/$v/q*.md 2>/dev/null | wc -l)
  git add transcripts/$v harness/reviews/$v scripts/figures/specs/$v 2>/dev/null; git add transcripts/$v
  git diff --cached --quiet || git commit -q -m "전사: $y $l $n/22문항 (안티그래비티 작성, 클로드 검증)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
  git remote get-url origin >/dev/null 2>&1 && { git push -q origin HEAD:main || echo "$v: 푸시 실패"; }
  echo "== $v $n/22"
done
