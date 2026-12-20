#!/usr/bin/env python3
"""모의평가 대수 4점 선별 문항 작성·검증 하네스 (공용 .llm_slots/ 파일 락 준수).
run.py의 규칙·기계검사·렌더러·Claude 독립검증 로직을 그대로 재사용한다."""
from __future__ import annotations

import concurrent.futures as cf
import contextlib
import fcntl
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import run as R  # reuse RULES, DRAFT, REVIEW, mech, assemble, review_prompt, hms

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOCKS_DIR = pathlib.Path("/home/ubuntu/clev-mathlab-v2/.llm_slots")
WRITER_MODEL = os.environ.get("WRITER_MODEL", "gemini-4-neon-high")
REVIEWER_MODEL = os.environ.get("REVIEWER_MODEL", "opus")
REVIEWER_EFFORT = os.environ.get("REVIEWER_EFFORT", "medium")
MAX_ROUNDS = int(os.environ.get("MAX_ROUNDS", "5"))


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
                    cwd="/tmp", env=_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=1200,
                )
            d = json.loads(p.stdout)
            if d.get("status") != "SUCCESS":
                raise RuntimeError(str(d)[:300])
            return _parse(d.get("structured_output") or d.get("response"))
        except Exception as e:
            if i == 3:
                raise RuntimeError(f"{label}: {e}")
            time.sleep(10 * (i + 1))


def call_reviewer(prompt, schema, label, cwd="/tmp", tools=""):
    for i in range(4):
        try:
            with slot("opus"):
                p = subprocess.run(
                    ["claude", "-p", "--model", REVIEWER_MODEL, "--effort", REVIEWER_EFFORT, "--output-format", "json",
                     "--json-schema", json.dumps(schema), "--tools", tools, "--setting-sources", "",
                     "--strict-mcp-config", "--no-session-persistence"],
                    input=prompt, cwd=cwd, env=_env(), capture_output=True, text=True, timeout=1200,
                )
            d = json.loads(p.stdout)
            if d.get("is_error"):
                raise RuntimeError(str(d.get("result"))[:300])
            return _parse(d.get("structured_output") or d.get("result"))
        except Exception as e:
            if i == 3:
                raise RuntimeError(f"{label}: {e}")
            time.sleep(10 * (i + 1))


def assemble_mock(d, M, Q, n, q, seg):
    ex_id = M["exam_id"]
    y, mo = ex_id.split("_")
    figs = [f"figures/q{n:02d}_fig{k}.svg" for k in range(1, len(d["figures"]) + 1)]
    o = [
        f"# {y}학년도 {int(mo)}월 모의평가 수학 공통 {n}번 — {M['channel_name']}",
        "",
        f"- **영상 링크**: https://www.youtube.com/watch?v={Q['video_id']}&t={int(Q['start_sec'])}s",
        f"- **채널명**: {M['channel_name']}",
        f"- **구간**: `{R.hms(Q['start_sec'])}` ~ `{R.hms(Q['end_sec'])}`",
        f"- **원본 자막 출처**: `{Q['raw']}` (YouTube Korean {M['caption']})",
        f"- **정답**: `{q['answer']}`",
        "- **그래프/도형 복원**: " + ("있음 (" + ", ".join(f"`{f}`" for f in figs) + ")" if figs else "해당 없음 (대수/계산 중심)"),
        "",
        "---",
        "",
        "## 전사 본문 (맥락 보존 · STT 오류 교정)",
        "",
        d["body"].strip(),
        "",
    ]
    if figs:
        o += ["## 복원된 풀이 그래프 / 도형", "", "> ※ 본 SVG는 영상 프레임 캡처가 아니라, 강사의 전사 맥락(지시어 포함)과 평가원 기출 문항의 정확한 수식을 바탕으로 추론·복원한 벡터 도식입니다.", ""]
        for p, f in zip(figs, d["figures"]):
            o += [f"![{y} {int(mo)}월 모평 공통 {n}번 — {f['title'].replace('[','(').replace(']',')')}]({p})", ""]
            o += [f"- **그림 {x['mark']} (\"{x['phrase']}\" / `{x['time']}`)**: {x['meaning']}" for x in f["labels"]] + [""]
    o += ["---", "", "## 교정 메모 (주요 STT 수정 내역)", ""]
    o += ([f"- `{c['time']}`: `{c['wrong'].replace('`','')}` → {c['right']} (근거: {c['basis']})" for c in d["corrections"]] or ["- 주요 수정 없음"])
    return "\n".join(o) + "\n"


def one_task(task):
    ex, lect, n = task
    out = ROOT / f"transcripts/{ex}/{lect}"
    log = ROOT / f"harness/reviews/{ex}/{lect}/q{n:02d}.json"
    if (out / f"q{n:02d}.md").exists():
        return ex, lect, n, "skip", 0
    M = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    Q = M["questions"][str(n)]
    q = next(x for x in json.loads((ROOT / f"metadata/exams/{ex}_common.json").read_text(encoding="utf-8"))["questions"] if x["no"] == n)
    ts = json.loads((ROOT / Q["raw"]).read_text(encoding="utf-8"))[0]["timestamped"]
    seg = [x for x in ts if Q["start_sec"] - 0.05 <= x["start"] < Q["end_sec"] + 0.05]
    cap = "\n".join(f"[{R.hms(x['start'])}] {x['text']}" for x in seg)
    prob = json.dumps(q, ensure_ascii=False, indent=1)
    y, mo = ex.split("_")
    base = f"너는 수능 수학 해설강의 전사 편집자다. {y}학년도 {int(mo)}월 모의평가 공통 {n}번, 강사 {M['channel_name']}.\n\n{R.RULES}\n\n[문항 정본]\n{prob}\n\n[자동자막 원본]\n{cap}"
    tmp = pathlib.Path(tempfile.mkdtemp(prefix=f"mock_{ex}_{lect}_q{n:02d}_"))
    tag = f"{ex}-{lect}-q{n:02d}"
    hist, d, iss = [], None, []
    try:
        for r in range(1, MAX_ROUNDS + 1):
            p = base if d is None else base + "\n\n[이전 원고]\n" + json.dumps(d, ensure_ascii=False) + "\n\n[검증자 반려 사유 — 하나씩 검산하고 모두 반영해 전체 JSON 재제출]\n" + json.dumps(iss, ensure_ascii=False, indent=1)
            d = call_writer(p, R.DRAFT, f"{tag}-w{r}")
            for f in tmp.iterdir():
                f.unlink()
            bad, rec = R.mech(d, seg, q, tmp)
            if bad:
                iss = [{"severity": "blocker", "category": "format", "where": "기계 검사", "problem": b, "fix": "지적된 항목을 고쳐라"} for b in bad]
                hist.append({"round": r, "by": "mechanical", "verdict": "revise", "recall": rec, "issues": iss})
                continue
            md = assemble_mock(d, M, Q, n, q, seg)
            pngs = sorted(x.name for x in tmp.glob("*.png"))
            v = call_reviewer(R.review_prompt(q, prob, cap, md, pngs, iss), R.REVIEW, f"{tag}-r{r}", cwd=str(tmp), tools="Read" if pngs else "")
            blk = [i for i in v["issues"] if i["severity"] == "blocker"]
            ok = v["verdict"] == "pass" and not blk
            hist.append({"round": r, "by": "claude", "verdict": "pass" if ok else "revise", "recall": rec, "issues": v["issues"]})
            iss = v["issues"]
            if ok:
                if pngs:
                    (out / "figures").mkdir(exist_ok=True)
                sp = ROOT / f"scripts/figures/specs/{ex}/{lect}"
                for k in range(1, len(d["figures"]) + 1):
                    sp.mkdir(parents=True, exist_ok=True)
                    shutil.copy(tmp / f"fig{k}.svg", out / f"figures/q{n:02d}_fig{k}.svg")
                    shutil.copy(tmp / f"fig{k}.json", sp / f"q{n:02d}_fig{k}.json")
                (out / f"q{n:02d}.md").write_text(md, encoding="utf-8")
                return ex, lect, n, "pass", r
        (ROOT / "harness/runs/rejected").mkdir(parents=True, exist_ok=True)
        (ROOT / f"harness/runs/rejected/{tag}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        return ex, lect, n, "REJECTED", MAX_ROUNDS
    finally:
        if hist:
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text(json.dumps({"final": hist[-1]["verdict"], "rounds": hist}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    flt = sys.argv[1:]
    tasks = []
    for mp in sorted(ROOT.glob("transcripts/*_*/**/meta.json")):
        M = json.loads(mp.read_text(encoding="utf-8"))
        if M.get("exam_type") != "mock_subset":
            continue
        ex, lect = M["exam_id"], M["lecturer"]
        if flt and ex not in flt and f"{ex}/{lect}" not in flt:
            continue
        for n in sorted(int(k) for k in M["questions"]):
            tasks.append((ex, lect, n))
    print(f"Total mock tasks: {len(tasks)}", flush=True)
    bad = 0
    with cf.ThreadPoolExecutor(int(os.environ.get("WORKERS", "3"))) as pool:
        fs = {pool.submit(one_task, t): t for t in tasks}
        for f in cf.as_completed(fs):
            t = fs[f]
            try:
                ex, lect, n, st, rnd = f.result()
            except Exception as e:
                ex, lect, n, st, rnd = t[0], t[1], t[2], f"ERR {type(e).__name__}: {str(e)[:200]}", 0
            bad += st not in ("pass", "skip")
            print(f"{ex} {lect} q{n:02d} {st} rounds={rnd}", flush=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
