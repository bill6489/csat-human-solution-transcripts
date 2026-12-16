#!/usr/bin/env python3
"""기출 문제지 이미지 → metadata/exams/{year}_common.json. 안티그래비티 판독, 클로드 대조, 반려 시 재작성."""
import json, pathlib, sys
from engines import ROOT, writer, reviewer
IMG = pathlib.Path.home() / ".cache/csat/exams"
Q = {"type": "object", "required": ["no", "problem", "choices", "answer", "points", "topic", "key_conditions", "figure"],
     "properties": {"no": {"type": "integer"}, "problem": {"type": "string"}, "choices": {"type": "array", "items": {"type": "string"}},
      "answer": {"type": "string"}, "points": {"type": "integer"}, "topic": {"type": "string"},
      "key_conditions": {"type": "array", "items": {"type": "string"}}, "figure": {"type": "string"}}}
DRAFT = {"type": "object", "required": ["questions"], "properties": {"questions": {"type": "array", "items": Q}}}
REVIEW = {"type": "object", "required": ["verdict", "issues"], "properties": {"verdict": {"enum": ["pass", "revise"]},
     "issues": {"type": "array", "items": {"type": "object", "required": ["no", "problem", "fix"],
      "properties": {"no": {"type": "integer"}, "problem": {"type": "string"}, "fix": {"type": "string"}}}}}}

def main(y):
    files = ", ".join([f"{y}_p{i}.png" for i in range(1, 9)] + [f"{y}_ans.png"])
    base = f"""현재 디렉터리의 이미지 {files} 를 직접 열어 보고 {y}학년도 수능 수학 홀수형 공통과목 1~22번을 정확히 옮겨라.
이미지 파일 읽기 외의 작업(파일 쓰기, 웹 검색, 명령 실행)은 하지 마라. 기억에 의존하지 말고 이미지에 인쇄된 대로 옮긴다.
- problem: 발문 전체. 수식은 $...$ LaTeX. 빈칸 추론이면 (가)(나)(다) 풀이 전문도 포함.
- choices: 1~15번은 보기 5개(번호 기호 제외, LaTeX), 16~22번은 빈 배열.
- answer: {y}_ans.png 정답표 공통과목 값. 객관식은 ①~⑤ 기호, 단답형은 정수 문자열.
- points: 배점, topic: 단원명, key_conditions: 핵심 조건, figure: 인쇄된 그림이 있으면 그 그림의 점·도형·관계를 글로 정확히 묘사, 없으면 빈 문자열."""
    draft = writer(base, DRAFT, f"exam{y}-w0", cwd=IMG)
    for r in range(1, 5):
        nos = [q["no"] for q in draft["questions"]]
        auto = [] if nos == list(range(1, 23)) else [{"no": 0, "problem": f"문항 번호가 1~22가 아님: {nos}", "fix": "22문항을 순서대로"}]
        rev = reviewer(f"""너는 검증자다. 현재 디렉터리의 {files} 를 모두 Read로 열어 아래 JSON이 문제지·정답표와 일치하는지 22문항 전부 대조하라.
수식의 계수·지수·부호·부등호·구간·조건·보기·정답·배점의 불일치만 issues로 보고한다(표현 취향은 제외). 가능한 문항은 직접 풀어 정답과 맞는지도 확인하라.
불일치가 하나라도 있으면 verdict=revise, 없으면 pass.\n\n{json.dumps(draft, ensure_ascii=False)}""", REVIEW, f"exam{y}-r{r}", cwd=IMG, tools="Read")
        issues = auto + rev["issues"]
        print(y, "round", r, rev["verdict"], json.dumps(issues, ensure_ascii=False)[:1500], flush=True)
        if rev["verdict"] == "pass" and not auto:
            out = ROOT / f"metadata/exams/{y}_common.json"
            out.write_text(json.dumps({"year": y, "form": "홀수형", "review_rounds": r, "questions": draft["questions"]}, ensure_ascii=False, indent=1) + "\n")
            return
        draft = writer(base + "\n\n[이전 초안]\n" + json.dumps(draft, ensure_ascii=False) + "\n\n[검증자 지적 — 이미지를 다시 보고 사실이면 모두 고쳐 22문항 전체를 다시 제출]\n" + json.dumps(issues, ensure_ascii=False), DRAFT, f"exam{y}-w{r}", cwd=IMG)
    sys.exit(f"{y}: 4회 검증에도 통과 못 함")

if __name__ == "__main__": main(int(sys.argv[1]))
