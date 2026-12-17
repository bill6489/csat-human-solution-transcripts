#!/usr/bin/env python3
"""영상별 22문항 경계 확정: 안티그래비티 제안 → 기계 검사 + 클로드 검증 → transcripts/{year}/{lecturer}/meta.json"""
import json, re, sys
from engines import ROOT, writer, reviewer
V = {("2027", "eohfficial"): "8b6cVodSGmA", ("2027", "durundurun"): "whL0yqwqOLI", ("2026", "eohfficial"): "LMqpyIMOMqE", ("2026", "kim_donghwan"): "2Lvli76kn3k",
     ("2025", "eohfficial"): "LgyGhI8ye4c", ("2025", "kim_donghwan"): "pmywaoH6-0c", ("2024", "eohfficial"): "gdcisxia9ZM", ("2024", "kim_donghwan"): "dWmxWmWSeK4",
     ("2023", "eohfficial"): "hnsh2xd2HSM", ("2023", "kim_jaeyeon"): "pF9lxqNlSik"}
EXTRA = {("2023", "eohfficial", 14): ("ePyZAt_sOr0", "eohfficial_q14")}
SEG = {"type": "object", "required": ["starts", "end"], "properties": {"starts": {"type": "array", "items": {"type": "object", "required": ["no", "start"],
       "properties": {"no": {"type": "integer"}, "start": {"type": "number"}}}}, "end": {"type": "number"}}}
REV = {"type": "object", "required": ["verdict", "issues"], "properties": {"verdict": {"enum": ["pass", "revise"]}, "issues": {"type": "array", "items": {"type": "string"}}}}

def main(y, l):
    v = V[y, l]; d = json.loads((ROOT / f"raw/{y}/{v}_{l}_raw.json").read_text())[0]; ts = d["timestamped"]
    # 통합 영상은 선택과목 자막이 길어 명령줄 인자 한도(128KiB)를 넘으므로, 22번 챕터 시작 + 25분까지만 쓴다
    m = re.search(r"공통\s*22번\s*([\d:]{4,})|([\d:]{4,})\s*공통\s*22번", d.get("description") or "")
    if m:
        lim = 0
        for k in (m[1] or m[2]).split(":"): lim = lim * 60 + int(k)
        ts = [x for x in ts if x["start"] <= lim + 1500]
    need = [n for n in range(1, 23) if (y, l, n) not in EXTRA]
    ex = json.loads((ROOT / f"metadata/exams/{y}_common.json").read_text())["questions"]
    probs = "\n".join(f"{q['no']}. {q['problem'][:160]} (정답 {q['answer']})" for q in ex)
    lines = "\n".join(f"[{x['start']:.1f}] {x['text']}" for x in ts)
    base = f"""{y}학년도 수능 수학 해설강의 자동자막에서 공통 {need[0]}~{need[-1]}번 각 문항 풀이가 시작되는 시각(초)을 찾아라. 도구를 쓰지 말고 아래 자료만 보라.
- 대상 문항 번호: {need}
- start는 반드시 자막 줄의 [시각] 값 중 하나. 강사가 그 문항으로 넘어가는 첫 발화가 들어 있는 줄을 고른다(한 줄에 앞 문항 끝과 섞여 있으면 그 줄).
- 강사가 번호를 말하지 않는 문항도 많으니 문제 내용·정답으로 식별하라.
- end는 마지막 22번 풀이가 끝나는 시각(선택과목·마무리 인사 시작 시각).
[영상 설명란(챕터가 있으면 참고, 수 초 오차 가능)]\n{d.get('description')}\n[문항]\n{probs}\n[자막]\n{lines}"""
    s = writer(base, SEG, f"seg-{y}-{l}-w0")
    for r in range(1, 6):
        S = {q["no"]: q["start"] for q in s["starts"]}; auto = []
        if sorted(S) != need: auto.append(f"문항 번호가 {need}와 다름: {sorted(S)}")
        t = [S[n] for n in sorted(S)] + [s["end"]]
        if any(b <= a for a, b in zip(t, t[1:])): auto.append("시작 시각이 단조증가가 아님")
        known = [x["start"] for x in ts]
        for n in S:
            if min(abs(S[n] - k) for k in known) > .06: auto.append(f"{n}번 시작 {S[n]}이 자막 시각이 아님")
        win = []
        for n, b in [(str(k), S[k]) for k in sorted(S)] + [("끝", s["end"])]:
            i = min(range(len(ts)), key=lambda k: abs(known[k] - b))
            win.append(f"### {n} 경계 {b}\n" + "\n".join(("=>" if k == i else "  ") + f"[{known[k]:.1f}] {ts[k]['text']}" for k in range(max(0, i - 5), min(len(ts), i + 9))))
        rev = reviewer(f"너는 검증자다. 해설강의 자동자막의 문항 경계가 맞는지 확인하라. '=>' 줄이 해당 문항의 첫 줄이어야 한다(앞 문항 끝과 한 줄에 섞이는 것은 허용, 1~2줄 이내 오차 허용). 문항 내용과 어긋나거나, 다른 문항 풀이를 자르는 경계만 issues에 문항 번호·근거·올바른 시각과 함께 적고 revise, 없으면 pass.\n[문항]\n{probs}\n\n[경계]\n" + "\n".join(win), REV, f"seg-{y}-{l}-r{r}")
        iss = auto + rev["issues"]; print(y, l, r, rev["verdict"], iss, flush=True)
        if rev["verdict"] == "pass" and not auto: break
        s = writer(base + f"\n\n[이전 답]\n{json.dumps(s)}\n[검증자 지적 — 확인 후 고쳐 전체 재제출]\n" + json.dumps(iss, ensure_ascii=False), SEG, f"seg-{y}-{l}-w{r}")
    else: sys.exit(f"{y} {l}: 경계 확정 실패")
    ks = sorted(S); Q = {}
    for i, n in enumerate(ks):
        Q[n] = {"video_id": v, "raw": f"raw/{y}/{v}_{l}_raw.json", "start_sec": S[n], "end_sec": S[ks[i + 1]] if i + 1 < len(ks) else s["end"]}
    for (yy, ll, n), (ev, slug) in EXTRA.items():
        if (yy, ll) == (y, l):
            e = json.loads((ROOT / f"raw/{y}/{ev}_{slug}_raw.json").read_text())[0]
            Q[n] = {"video_id": ev, "raw": f"raw/{y}/{ev}_{slug}_raw.json", "start_sec": e["timestamped"][0]["start"], "end_sec": e["video_duration_seconds"], "note": "본영상에 없는 문항 — 같은 채널의 보완 영상"}
    o = ROOT / f"transcripts/{y}/{l}"; o.mkdir(parents=True, exist_ok=True)
    (o / "meta.json").write_text(json.dumps({"year": int(y), "lecturer": l, "channel_name": d["channel_name"], "title": d["title"], "video_id": v, "url": d["url"], "video_duration_seconds": d["video_duration_seconds"],
        "caption": "auto-generated" if d["is_generated"] else "manual", "questions": {str(n): Q[n] for n in sorted(Q)}}, ensure_ascii=False, indent=1) + "\n")

if __name__ == "__main__": main(*sys.argv[1:3])
