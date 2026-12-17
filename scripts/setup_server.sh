#!/usr/bin/env bash
# 새 서버 준비: 파이썬 가상환경, 한글 폰트, 기출 PDF→이미지. 로그인과 토큰은 docs/MIGRATION.md 참고.
set -euo pipefail
C="$HOME/.cache/csat"; F="$HOME/.local/share/fonts"; mkdir -p "$C/exams" "$F"
[ -x "$C/venv/bin/python" ] || python3 -m venv "$C/venv"   # 실패하면: sudo apt install python3-venv
"$C/venv/bin/pip" -q install numpy scipy matplotlib pymupdf sympy resvg-py
[ -s "$F/NotoSansCJKkr-Regular.otf" ] || curl -fsSL -o "$F/NotoSansCJKkr-Regular.otf" https://github.com/notofonts/noto-cjk/raw/main/Sans/OTF/Korean/NotoSansCJKkr-Regular.otf
# 기출 이미지는 정본(metadata/exams)을 다시 만들 때만 필요하다: setup_server.sh --exams
if [ "${1:-}" = --exams ]; then
  for y in 2023 2024 2025 2026 2027; do n=0
    for u in $(curl -fsSL "https://data.likasuni.com/suneung/$y/math/" | grep -oE 'https://drive.google.com/uc\?export=download&(amp;)?id=[A-Za-z0-9_-]+' | sed 's/&amp;/\&/' | awk '!s[$0]++'); do n=$((n+1)); curl -fsSL -o "$C/exams/${y}_$n.pdf" "$u"; done
  done
  "$C/venv/bin/python" - <<'P'
import os, pymupdf
B = os.path.expanduser("~/.cache/csat/exams/")
for y in range(2023, 2028):   # _1 문제지, _2 해설, _3 정답표
    d = pymupdf.open(f"{B}{y}_1.pdf")
    for i in range(8): d[i].get_pixmap(dpi=130).save(f"{B}{y}_p{i+1}.png")
    pymupdf.open(f"{B}{y}_3.pdf")[0].get_pixmap(dpi=110).save(f"{B}{y}_ans.png")
P
fi
echo "준비 완료"
