"""작성자(안티그래비티 agy)와 검증자(클로드 claude) 호출 래퍼.
두 엔진 모두 저장소에 직접 쓰지 않고 JSON만 반환하며, 파일 저장은 하네스가 한다."""
import json, os, pathlib, subprocess, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
RUNS = ROOT / "harness/runs"
WRITER_MODEL = os.environ.get("WRITER_MODEL", "gemini-4-neon-high")
REVIEWER_MODEL = os.environ.get("REVIEWER_MODEL", "opus")
REVIEWER_EFFORT = os.environ.get("REVIEWER_EFFORT", "high")

class EngineError(RuntimeError): pass

def _env():
    # 하위 프로세스에 시크릿과 중첩 세션 변수를 넘기지 않는다
    return {k: v for k, v in os.environ.items()
            if k != "APIFY_API_TOKEN" and not k.startswith("CLAUDE_CODE_") and k != "CLAUDECODE"}

def _log(rec):
    RUNS.mkdir(parents=True, exist_ok=True)
    with open(RUNS / "usage.jsonl", "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

def _run(cmd, prompt, cwd, timeout):
    p = subprocess.run(cmd, input=prompt, text=True, capture_output=True, cwd=cwd, timeout=timeout, env=_env())
    try:
        return json.loads(p.stdout)
    except ValueError:
        raise EngineError(f"{cmd[0]} rc={p.returncode} out={p.stdout[-400:]!r} err={p.stderr[-400:]!r}")

def _parse(x):
    if isinstance(x, dict): return x
    s = (x or "").strip()
    if s.startswith("```"): s = s.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(s)

def _retry(fn, label, tries=3):
    for i in range(tries):
        try: return fn()
        except (EngineError, ValueError, subprocess.TimeoutExpired) as e:
            err = e; time.sleep(15 * (i + 1))
    raise EngineError(f"{label}: {err}")

def writer(prompt, schema, label, cwd=None, timeout=1500):
    def go():
        t = time.time()
        d = _run(["agy", "--model", WRITER_MODEL, "--output-format", "json", "--json-schema", json.dumps(schema), "-p", prompt],
                 None, cwd or "/tmp", timeout)
        if d.get("status") != "SUCCESS": raise EngineError(str(d)[:400])
        _log({"role": "writer", "label": label, "s": round(time.time() - t), "usage": d.get("usage")})
        return _parse(d.get("structured_output") or d.get("response"))
    return _retry(go, label)

def reviewer(prompt, schema, label, cwd=None, tools="", timeout=1500):
    def go():
        t = time.time()
        d = _run(["claude", "-p", "--model", REVIEWER_MODEL, "--effort", REVIEWER_EFFORT, "--output-format", "json",
                  "--json-schema", json.dumps(schema), "--tools", tools, "--setting-sources", "",
                  "--strict-mcp-config", "--no-session-persistence"], prompt, cwd or "/tmp", timeout)
        if d.get("is_error"): raise EngineError(str(d.get("result"))[:400])
        _log({"role": "reviewer", "label": label, "s": round(time.time() - t), "usd": d.get("total_cost_usd")})
        return _parse(d.get("structured_output") or d.get("result"))
    return _retry(go, label)
