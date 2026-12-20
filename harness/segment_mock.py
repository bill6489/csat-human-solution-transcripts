#!/usr/bin/env python3
"""모의평가 대수 4점 선별 문항 경계 확정 -> transcripts/{exam_id}/{lecturer}/meta.json
공용 .llm_slots/ 파일 락 사용. 2025_09 kim_donghwan 처럼 객관식/주관식 2개 영상이 나뉜 경우도 지원."""
from __future__ import annotations

import concurrent.futures as cf
import contextlib
import fcntl
import json
import os
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOCKS_DIR = pathlib.Path("/home/ubuntu/clev-mathlab-v2/.llm_slots")
WRITER_MODEL = os.environ.get("WRITER_MODEL", "gemini-4-neon-high")
REVIEWER_MODEL = os.environ.get("REVIEWER_MODEL", "opus")
REVIEWER_EFFORT = os.environ.get("REVIEWER_EFFORT", "medium")

SEG = {
    "type": "object",
    "required": ["starts", "end"],
    "properties": {
        "starts": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["no", "start"],
                "properties": {"no": {"type": "integer"}, "start": {"type": "number"}},
            },
        },
        "end": {"type": "number"},
    },
}
REV = {
    "type": "object",
    "required": ["verdict", "issues"],
    "properties": {"verdict": {"enum": ["pass", "revise"]}, "issues": {"type": "array", "items": {"type": "string"}}},
}


def _env():
    return {
        k: v
        for k, v in os.environ.items()
        if k != "APIFY_API_TOKEN" and not k.startswith("CLAUDE_CODE_") and k != "CLAUDECODE"
    }


@contextlib.contextmanager
def slot(bucket: str):
    LOCKS_DIR.mkdir(parents=True, exist_ok=True)
    fhs = [open(LOCKS_DIR / f"{bucket}_{i}.lock", "a+") for i in range(6)]
    held = None
    try:
        while held is None:
            for fh in fhs:
                try:
                    fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    held = fh
                    break
                except BlockingIOError:
                    continue
            if held is None:
                time.sleep(0.25)
        for lp in (LOCKS_DIR / f"{bucket}_pace.lock", LOCKS_DIR / "global_pace.lock"):
            with open(lp, "a+") as pf:
                fcntl.flock(pf, fcntl.LOCK_EX)
                try:
                    pf.seek(0)
                    last = float(pf.read().strip() or 0)
                    w = 1.0 - (time.time() - last)
                    if w > 0:
                        time.sleep(w)
                    pf.seek(0); pf.truncate(); pf.write(f"{time.time():.6f}"); pf.flush()
                finally:
                    fcntl.flock(pf, fcntl.LOCK_UN)
        yield
    finally:
        if held:
            fcntl.flock(held, fcntl.LOCK_UN)
        for fh in fhs:
            fh.close()


def _parse(x):
    if isinstance(x, dict):
        return x
    s = (x or "").strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(s)


def call_writer(prompt, schema, label):
    for i in range(4):
        try:
            with slot("gemini"):
                p = subprocess.run(
                    ["agy", "--model", WRITER_MODEL, "--output-format", "json", "--disable-slash-commands", "--sandbox", "--json-schema", json.dumps(schema), "-p", prompt],
                    cwd="/tmp", env=_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=900,
                )
            d = json.loads(p.stdout)
            if d.get("status") != "SUCCESS":
                raise RuntimeError(str(d)[:300])
            return _parse(d.get("structured_output") or d.get("response"))
        except Exception as e:
            if i == 3:
                raise RuntimeError(f"{label}: {e}")
            time.sleep(10 * (i + 1))


def call_reviewer(prompt, schema, label):
    for i in range(4):
        try:
            with slot("opus"):
                p = subprocess.run(
                    ["claude", "-p", "--model", REVIEWER_MODEL, "--effort", REVIEWER_EFFORT, "--output-format", "json",
                     "--json-schema", json.dumps(schema), "--tools", "", "--setting-sources", "",
                     "--strict-mcp-config", "--no-session-persistence"],
                    input=prompt, cwd="/tmp", env=_env(), capture_output=True, text=True, timeout=900,
                )
            d = json.loads(p.stdout)
            if d.get("is_error"):
                raise RuntimeError(str(d.get("result"))[:300])
            return _parse(d.get("structured_output") or d.get("result"))
        except Exception as e:
            if i == 3:
                raise RuntimeError(f"{label}: {e}")
            time.sleep(10 * (i + 1))


def segment_one_raw(exam_id: str, raw_path: pathlib.Path, need: list[int], exam_qs: dict[int, dict]) -> tuple[dict, dict[int, dict]]:
    d = json.loads(raw_path.read_text(encoding="utf-8"))[0]
    ts = d["timestamped"]
    # Trim combined videos after 공통 22번 + 20min (or 120KB safety)
    m = re.search(r"공통\s*22번?\s*(\d{1,2}:\d{2}(?::\d{2})?)|(\d{1,2}:\d{2}(?::\d{2})?)\s*공통\s*22번?", d.get("description") or "")
    if m:
        lim = 0
        for k in (m[1] or m[2]).split(":"):
            lim = lim * 60 + int(k)
        ts = [x for x in ts if x["start"] <= lim + 1200]
    # Also cap total lines chars if still huge (> 100KB)
    lines_list = [f"[{x['start']:.1f}] {x['text']}" for x in ts]
    while sum(len(l) + 1 for l in lines_list) > 95000 and len(ts) > 100:
        ts = ts[:-50]
        lines_list = [f"[{x['start']:.1f}] {x['text']}" for x in ts]
    lines = "\n".join(lines_list)
    probs = "\n".join(f"{n}. {exam_qs[n]['problem'][:220]} (정답 {exam_qs[n]['answer']})" for n in need)
    # Build target schema: we need start AND end for each target question!
    qseg = {
        "type": "object",
        "required": ["questions"],
        "properties": {
            "questions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["no", "start", "end"],
                    "properties": {"no": {"type": "integer"}, "start": {"type": "number"}, "end": {"type": "number"}},
                },
            }
        },
    }
    base = f"""{exam_id} 모의평가 해설강의 자동자막에서 아래 지정 문항들({need})의 풀이 시작 시각(start)과 종료 시각(end, 다음 문항 시작 시각 또는 마무리 직전 시각)을 정확히 찾아라.
도구를 쓰지 말고 아래 자료만 보라.
- 대상 문항 번호: {need} (다른 번호는 출력하지 않는다)
- start와 end는 반드시 자막 줄의 [시각] 값 중 하나이거나 영상 끝 시각({d['video_duration_seconds']})이어야 한다.
- start는 강사가 그 문항 풀이를 시작하는 첫 줄, end는 그 문항 풀이가 끝나고 다음 문항(또는 선택과목/인사)으로 넘어가는 줄의 시각이다.
- 강사가 번호를 생략해도 문제 식·수치·정답으로 식별하라.
[영상 설명란]
{(d.get('description') or '')[:3000]}
[대상 문항]
{probs}
[자막]
{lines}"""
    s = call_writer(base, qseg, f"seg-{exam_id}-{raw_path.stem}-w0")
    known = [x["start"] for x in ts]
    dur = float(d["video_duration_seconds"])
    for r in range(1, 5):
        Q = {q["no"]: (float(q["start"]), float(q["end"])) for q in s["questions"]}
        auto = []
        if sorted(Q) != sorted(need):
            auto.append(f"번호 불일치: got={sorted(Q)} want={sorted(need)}")
        for n, (st, en) in Q.items():
            if st >= en:
                auto.append(f"{n}번 start({st}) >= end({en})")
            if min(abs(st - k) for k in known) > 0.2:
                auto.append(f"{n}번 start({st})가 자막 시각에 없음")
            if en < dur - 5 and min(abs(en - k) for k in known) > 0.2:
                auto.append(f"{n}번 end({en})가 자막 시각에 없음")
        win = []
        for n in sorted(Q):
            st, en = Q[n]
            i1 = min(range(len(ts)), key=lambda k: abs(known[k] - st))
            i2 = min(range(len(ts)), key=lambda k: abs(known[k] - en))
            win.append(f"### Q{n} start={st}\n" + "\n".join(("=>" if k == i1 else "  ") + f"[{known[k]:.1f}] {ts[k]['text']}" for k in range(max(0, i1 - 3), min(len(ts), i1 + 6))))
            win.append(f"### Q{n} end={en}\n" + "\n".join(("=>" if k == i2 else "  ") + f"[{known[k]:.1f}] {ts[k]['text']}" for k in range(max(0, i2 - 5), min(len(ts), i2 + 4))))
        rev = call_reviewer(
            f"너는 검증자다. 모의평가 해설강의 자동자막에서 각 지정 문항({need})의 풀이 구간(start~end)이 맞는지 확인하라. "
            "앞 문항 끝과 한 줄 섞이거나 1~2줄 오차는 허용. 다른 문항이 크게 섞이거나 해당 문항 풀이가 잘렸을 때만 issues에 구체적 시각과 함께 적고 revise, 아니면 pass.\n"
            f"[대상 문항]\n{probs}\n\n[경계]\n" + "\n".join(win),
            REV,
            f"seg-{exam_id}-{raw_path.stem}-r{r}",
        )
        iss = auto + rev["issues"]
        print(f"SEG {exam_id} {raw_path.stem} r{r} {rev['verdict']} {iss}", flush=True)
        if rev["verdict"] == "pass" and not auto:
            rel_raw = str(raw_path.relative_to(ROOT))
            return d, {
                n: {"video_id": d["video_id"], "raw": rel_raw, "start_sec": Q[n][0], "end_sec": Q[n][1]}
                for n in sorted(need)
            }
        s = call_writer(base + f"\n\n[이전 답]\n{json.dumps(s)}\n[지적 — 수정 후 전체 재제출]\n{json.dumps(iss, ensure_ascii=False)}", qseg, f"seg-{exam_id}-{raw_path.stem}-w{r}")
    raise RuntimeError(f"경계 확정 실패: {exam_id} {raw_path.stem}")


JOBS = [
    ("2025_06", "eohfficial", [("8KpFTgnZzH0_eohfficial_raw.json", [10, 14, 20, 22])]),
    ("2025_06", "kim_donghwan", [("RRhSCpzf6RU_kim_donghwan_raw.json", [10, 14, 20, 22])]),
    ("2025_09", "eohfficial", [("adtr7iwtlGw_eohfficial_raw.json", [10, 12, 14, 20, 22])]),
    ("2025_09", "kim_donghwan", [("5JIjXHP7Tks_kim_donghwan_obj_raw.json", [10, 12, 14]), ("_YWbOk9N_SA_kim_donghwan_subj_raw.json", [20, 22])]),
    ("2026_06", "eohfficial", [("YdHTpydLrjI_eohfficial_raw.json", [10, 12, 14, 20, 22])]),
    ("2026_06", "gangmath", [("7ir4q953KD4_gangmath_raw.json", [10, 12, 14, 20, 22])]),
    ("2026_09", "eohfficial", [("uh074A4is_M_eohfficial_raw.json", [10, 12, 14, 20, 22])]),
    ("2026_09", "kim_donghwan", [("WFdVG4Z2jZQ_kim_donghwan_raw.json", [10, 12, 14, 20, 22])]),
    ("2027_06", "eohfficial", [("RtZcqVBc4kQ_eohfficial_raw.json", [10, 12, 14, 20, 22])]),
    ("2027_06", "kim_donghwan", [("LSuVLFVELg8_kim_donghwan_raw.json", [10, 12, 14, 20, 22])]),
    ("2027_09", "eohfficial", [("2nqZAlbpiGY_eohfficial_raw.json", [10, 12, 14, 20, 22])]),
    ("2027_09", "kim_donghwan", [("kMh4baphPIM_kim_donghwan_raw.json", [10, 12, 14, 20, 22])]),
]


def run_job(job):
    ex, lect, parts = job
    out = ROOT / f"transcripts/{ex}/{lect}/meta.json"
    if out.exists():
        return f"SKIP {ex}/{lect}"
    exam_qs = {q["no"]: q for q in json.loads((ROOT / f"metadata/exams/{ex}_common.json").read_text(encoding="utf-8"))["questions"]}
    Q_all = {}
    d_main = None
    for fname, need in parts:
        raw_p = ROOT / "raw" / ex / fname
        d, qs = segment_one_raw(ex, raw_p, need, exam_qs)
        if d_main is None:
            d_main = d
        Q_all.update(qs)
    y, mo = ex.split("_")
    out.parent.mkdir(parents=True, exist_ok=True)
    meta = {
        "year": int(y),
        "month": int(mo),
        "exam_id": ex,
        "exam_type": "mock_subset",
        "lecturer": lect,
        "channel_name": d_main["channel_name"],
        "title": d_main["title"],
        "video_id": d_main["video_id"],
        "url": d_main["url"],
        "video_duration_seconds": d_main["video_duration_seconds"],
        "caption": "auto-generated" if d_main.get("is_generated", True) else "manual",
        "questions": {str(n): Q_all[n] for n in sorted(Q_all)},
    }
    out.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return f"DONE {ex}/{lect} qs={sorted(Q_all)}"


if __name__ == "__main__":
    flt = sys.argv[1:]
    jobs = [j for j in JOBS if not flt or f"{j[0]}/{j[1]}" in flt or j[0] in flt]
    with cf.ThreadPoolExecutor(3) as pool:
        for res in pool.map(run_job, jobs):
            print(res, flush=True)
