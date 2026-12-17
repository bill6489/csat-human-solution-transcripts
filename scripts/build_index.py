#!/usr/bin/env python3
"""meta.json·문항 파일·검증 기록에서 metadata/videos.json, 루트/연도별 README.md 를 생성한다."""
import json, pathlib, re
R = pathlib.Path(__file__).resolve().parent.parent; vids = []; tot = dict(n=0, om=0, svg=0, rev=0)
def hms(s): s = int(s); return f"{s//3600}:{s%3600//60:02d}:{s%60:02d}" if s >= 3600 else f"{s//60:02d}:{s%60:02d}"
for yd in sorted((p for p in (R / "transcripts").iterdir() if p.is_dir()), reverse=True):
    y = int(yd.name); ex = {q["no"]: q for q in json.loads((R / f"metadata/exams/{y}_common.json").read_text())["questions"]}; L = []
    for mp in sorted(yd.glob("*/meta.json")):
        M = json.loads(mp.read_text()); d = mp.parent; row = {}
        for n in range(1, 23):
            p = d / f"q{n:02d}.md"
            if not p.exists(): continue
            t = p.read_text(); rv = json.loads((R / f"harness/reviews/{y}/{d.name}/q{n:02d}.json").read_text())
            row[n] = dict(om=t.count("**[생략된 추론]**"), svg=len(re.findall(r"!\[.*?\]\(figures/", t)), r=len(rv["rounds"]))
        L.append((M, d.name, row)); tot["n"] += len(row)
        for k in ("om", "svg"): tot[k] += sum(x[k] for x in row.values())
        tot["rev"] += sum(x["r"] > 1 for x in row.values()); Q = M["questions"]
        extra = sorted({(q["video_id"], int(n)) for n, q in Q.items() if q["video_id"] != M["video_id"]})
        vids.append(dict(year=y, lecturer=d.name, channel_name=M["channel_name"], title=M["title"], url=M["url"], video_id=M["video_id"], duration_seconds=M["video_duration_seconds"], caption=M["caption"],
            common_range_sec=[min(q["start_sec"] for q in Q.values() if q["video_id"] == M["video_id"]), max(q["end_sec"] for q in Q.values() if q["video_id"] == M["video_id"])],
            supplementary=[dict(video_id=v, question=n, url=f"https://www.youtube.com/watch?v={v}") for v, n in extra], questions_done=len(row)))
    o = [f"# {y}학년도 수능 수학 공통 1~22번", ""] + [f"- **{M['channel_name']}** (`{s}/`): [{M['title']}]({M['url']})" for M, s, _ in L]
    o += ["", "추론 = `[생략된 추론]` 블록 수, 라운드 = 검증 통과까지 걸린 횟수.", "", "| 번호 | 단원 | 정답 | " + " | ".join(f"{M['channel_name']} | 추론 | SVG | 라운드" for M, _, _ in L) + " |", "|---|---|---|" + "---|---|---|---|" * len(L)]
    for n in range(1, 23):
        c = []
        for M, s, row in L:
            Q = M["questions"][str(n)]; x = row.get(n)
            c.append(f"[{hms(Q['start_sec'])}]({s}/q{n:02d}.md) | {x['om']} | {x['svg'] or '—'} | {x['r']}" if x else "진행 중 | — | — | —")
        o.append(f"| {n} | {ex[n]['topic'].replace('|','/')} | {ex[n]['answer']} | " + " | ".join(c) + " |")
    (yd / "README.md").write_text("\n".join(o) + "\n")
(R / "metadata/videos.json").write_text(json.dumps(vids, ensure_ascii=False, indent=1) + "\n")
o = f"""# 수능 문항 인간 풀이 전사 (CSAT Math Human Solution Transcripts)

2023~2027학년도 수능 수학 **공통 1~22번**에 대한 실제 인간 강사의 유튜브 해설강의를 연도별 2개씩 전사·교정한 아카이브.
사고 순서, 시행착오, 구어체를 보존하고 강사가 건너뛴 논리를 따로 표시한다.

**현황**: 문항-풀이 {tot['n']}/220 · `[생략된 추론]` {tot['om']}개 · 복원 SVG {tot['svg']}개 · 반려 후 재작성된 문항 {tot['rev']}개

| 학년도 | 강사 | 영상 | 길이 | 완료 |
|---|---|---|---|---|
""" + "\n".join(f"| [{v['year']}](transcripts/{v['year']}/README.md) | {v['channel_name']} | [{v['title'].replace('|','/')}]({v['url']})" + "".join(f" + [{s['question']}번 보완 영상]({s['url']})" for s in v["supplementary"]) + f" | {hms(v['duration_seconds'])} | {v['questions_done']}/22 |" for v in vids) + """

## 제작 방식
안티그래비티(작성) → 기계 검사 → 클로드(독립 검증) → 반려 사유와 함께 재작성. 통과본만 `transcripts/`에 저장하며 라운드별 판정은 `harness/reviews/`에 있다. 자세한 내용은 [harness/README.md](harness/README.md).
사람이 전 문항을 검수한 자료가 아니라 AI가 작성하고 AI가 검증한 자료이다.

## 표기 규칙
- 본문은 자동자막(STT) 오류만 고친 강사의 발화이고, 각 문단은 `[MM:SS]` 시각으로 시작한다. 강사가 실제로 한 말실수는 그대로 둔다.
- `> **[생략된 추론]**` 은 강사의 말이 아니라 건너뛴 전개·조건 확인·말실수 교정을 보충한 것이다.
- `(=$...$)` 는 "이거", "얘"가 가리키는 식, `[불명확]` 은 자막만으로 확정할 수 없는 부분이다.
- `[그림 ①]` 은 아래 SVG의 같은 번호와 대응한다.

## 그림
SVG는 **영상 프레임 캡처가 아니라** 전사와 기출 수식을 바탕으로 추론·복원한 것이다. 강사의 실제 판서와 다를 수 있다.
명세는 `scripts/figures/specs/`, 렌더러는 `scripts/figures/render_figure.py`.

## 원본과 저작권
`raw/` 는 Apify가 반환한 자막 원본(무수정)이다. 영상과 발화의 권리는 각 채널에, 기출 문항의 권리는 한국교육과정평가원에 있다. 이 저장소는 해당 권리자와 관련이 없으며, 자막·전사·문항에 대한 이용 허락을 부여하지 않는다. 원 강의는 각 문항의 영상 링크에서 볼 수 있다. 권리자가 이 저장소의 Issues로 요청하면 해당 자료를 내린다.

## 검증
`python3 scripts/validate_repo.py`
"""
(R / "README.md").write_text(o)
print(tot)
