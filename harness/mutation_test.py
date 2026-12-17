#!/usr/bin/env python3
"""검증자 감도 시험: 통과본에 알려진 오류를 심고 클로드가 blocker로 잡는지 본다. 통과본 파일은 바꾸지 않는다."""
import json, pathlib, re, subprocess, tempfile
from engines import ROOT, reviewer
from run import review_prompt, REVIEW, hms, PY, RENDER
def drop_para(t):  # 본문 중간 문단 하나를 통째로 삭제
    ps = t.split("\n\n"); i = [k for k, p in enumerate(ps) if p.startswith("**[")]; del ps[i[len(i) // 2]]; return "\n\n".join(ps)
def sub(a, b):
    def f(t):
        assert a in t, a
        return t.replace(a, b, 1)
    return f
T = [("eohfficial", 20, "부등호/해 선택 오류", sub("는 해는 $x_1 = \\frac{1}{6}b$뿐이다" if False else "$\\frac{b}{6} < b < \\frac{11}{6}b$", "$b < \\frac{b}{6} < \\frac{11}{6}b$")),
     ("eohfficial", 22, "주기 개수 오류", sub("$A$가 $12$개, $B$가 $12$개, $C$가 $11$개", "$A$가 $12$개, $B$가 $11$개, $C$가 $12$개")),
     ("eohfficial", 13, "극값 위치 오류", sub("$x=\\frac{8}{3}$에서 극솟값 $-\\frac{256}{27}$", "$x=\\frac{8}{3}$에서 극솟값 $-\\frac{128}{27}$")),
     ("durundurun", 12, "강사 실수를 추론에서 은폐", sub("(강사는 $+2d$를 우변으로 넘길 때 부호를 실수해 $2a = 9d$라고 말했으며, 뒤의 `[12:14]`에서 스스로 $-9d$로 바로잡는다.)", "(강사가 말한 $2a=9d$는 옳다.)")),
     ("durundurun", 13, "발화 문단 삭제", drop_para),
     ("eohfficial", 22, "대조군(무변경)", lambda t: t)]
hit = 0
for l, n, name, f in T:
    M = json.loads((ROOT / f"transcripts/2027/{l}/meta.json").read_text()); Q = M["questions"][str(n)]
    q = next(x for x in json.loads((ROOT / "metadata/exams/2027_common.json").read_text())["questions"] if x["no"] == n)
    seg = [x for x in json.loads((ROOT / Q["raw"]).read_text())[0]["timestamped"] if Q["start_sec"] - .05 <= x["start"] < Q["end_sec"]]
    md = f((ROOT / f"transcripts/2027/{l}/q{n:02d}.md").read_text())
    with tempfile.TemporaryDirectory() as d:
        sp = sorted((ROOT / f"scripts/figures/specs/2027/{l}").glob(f"q{n:02d}_fig*.json"))
        for k, s in enumerate(sp, 1): subprocess.run([PY, RENDER, str(s), f"{d}/fig{k}.svg", f"{d}/fig{k}.png"], check=True, capture_output=True)
        v = reviewer(review_prompt(q, json.dumps(q, ensure_ascii=False, indent=1), "\n".join(f"[{hms(x['start'])}] {x['text']}" for x in seg), md, [f"fig{k}.png" for k in range(1, len(sp) + 1)], []), REVIEW, f"mut-{l}-{n}", cwd=d, tools="Read" if sp else "")
    b = [i["problem"][:200] for i in v["issues"] if i["severity"] == "blocker"]
    print(f"[{name}] {l} q{n} → {v['verdict']} | {b}", flush=True)
