#!/usr/bin/env python3
"""무결성 검증: 220문항 완비, 검증 통과 기록, 정답·URL·시각 정합성, SVG XML·링크, 지시어 태그, 원본 자막 존재."""
import json, pathlib, re, sys, xml.etree.ElementTree as ET
R = pathlib.Path(__file__).resolve().parent.parent; err = []; st = dict(files=0, omitted=0, svg=0, rounds=0, revised=0)
metas = sorted(R.glob("transcripts/*/*/meta.json"))
full_metas = [mp for mp in metas if json.loads(mp.read_text()).get("exam_type") != "mock_subset"]
if len(full_metas) != 10: err.append(f"수능 영상 meta.json {len(full_metas)}/10")
for mp in metas:
    M = json.loads(mp.read_text()); d = mp.parent; ex_id = M.get("exam_id") or str(M["year"]); rel = d.relative_to(R / "transcripts")
    is_sub = M.get("exam_type") == "mock_subset"
    ans = {q["no"]: q["answer"] for q in json.loads((R / f"metadata/exams/{ex_id}_common.json").read_text())["questions"]}; used = set()
    q_nos = sorted(int(k) for k in M["questions"]) if is_sub else list(range(1, 23))
    for n in q_nos:
        p = d / f"q{n:02d}.md"; Q = M["questions"].get(str(n)); w = f"{rel}/q{n:02d}"
        if not Q: err.append(f"{w}: meta 없음"); continue
        if not Q["start_sec"] < Q["end_sec"]: err.append(f"{w}: 구간 역전")
        if not (R / Q["raw"]).exists(): err.append(f"{w}: raw 없음")
        if not p.exists(): err.append(f"{w}: 파일 없음"); continue
        t = p.read_text(); st["files"] += 1; st["omitted"] += t.count("**[생략된 추론]**")
        if f"watch?v={Q['video_id']}&t={int(Q['start_sec'])}s" not in t: err.append(f"{w}: 영상 링크 불일치")
        if f"- **정답**: `{ans[n]}`" not in t: err.append(f"{w}: 정답 불일치")
        for s in re.findall(r"!\[.*?\]\((figures/[^)]+)\)", t):
            used.add(s)
            try: ET.parse(d / s)
            except Exception as e: err.append(f"{w}: SVG {s} {e}")
        b, _, f = t.partition("## 복원된 풀이 그래프")
        if set(re.findall(r"\[그림 (.)\]", b)) != set(re.findall(r"- \*\*그림 (.) ", f)): err.append(f"{w}: 그림 태그-설명 불일치")
        rv = R / f"harness/reviews/{rel}/q{n:02d}.json"
        if not rv.exists() or json.loads(rv.read_text())["final"] != "pass": err.append(f"{w}: 클로드 검증 통과 기록 없음")
        else: k = len(json.loads(rv.read_text())["rounds"]); st["rounds"] += k; st["revised"] += k > 1
    have = {f"figures/{s.name}" for s in d.glob("figures/*.svg")}; st["svg"] += len(have)
    if have != used: err.append(f"{rel}: 참조되지 않거나 없는 SVG {have ^ used}")
print(json.dumps(st, ensure_ascii=False)); print("\n".join(err) or "모든 검증 통과"); sys.exit(bool(err))
