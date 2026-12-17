# 수능 문항 인간 풀이 전사 (CSAT Math Human Solution Transcripts)

2023~2027학년도 수능 수학 **공통 1~22번**에 대한 실제 인간 강사의 유튜브 해설강의를 연도별 2개씩 전사·교정한 아카이브.
사고 순서, 시행착오, 구어체를 보존하고 강사가 건너뛴 논리를 따로 표시한다.

**현황**: 문항-풀이 220/220 · `[생략된 추론]` 827개 · 복원 SVG 111개 · 반려 후 재작성된 문항 43개

| 학년도 | 강사 | 영상 | 길이 | 완료 |
|---|---|---|---|---|
| [2027](transcripts/2027/README.md) | 두런두런 수학 | [2027학년도 수능 수학 공통과목 전 문항 손풀이 / 1~22번](https://www.youtube.com/watch?v=whL0yqwqOLI) | 55:05 | 22/22 |
| [2027](transcripts/2027/README.md) | 어피셜 수학 | [2027학년도 수능 수학 전 문항 해설 (공통, 확통)](https://www.youtube.com/watch?v=8b6cVodSGmA) | 1:17:02 | 22/22 |
| [2026](transcripts/2026/README.md) | 어피셜 수학 | [2026학년도 수능 수학 전문항 해설 (공통, 확통, 미적분)](https://www.youtube.com/watch?v=LMqpyIMOMqE) | 1:54:04 | 22/22 |
| [2026](transcripts/2026/README.md) | [Official] 수학강사 김동환 | [2026학년도 수능 [공통] 전문항 해설강의 (251113)](https://www.youtube.com/watch?v=2Lvli76kn3k) | 1:23:13 | 22/22 |
| [2025](transcripts/2025/README.md) | 어피셜 수학 | [2025학년도 수능 수학 전문항 해설 (공통, 확통, 미적분)](https://www.youtube.com/watch?v=LgyGhI8ye4c) | 1:25:27 | 22/22 |
| [2025](transcripts/2025/README.md) | [Official] 수학강사 김동환 | [2025학년도 수능 [공통] 전문항 해설강의 (241114)](https://www.youtube.com/watch?v=pmywaoH6-0c) | 1:00:59 | 22/22 |
| [2024](transcripts/2024/README.md) | 어피셜 수학 | [2024학년도 수능 수학 공통 전문항 해설](https://www.youtube.com/watch?v=gdcisxia9ZM) | 49:17 | 22/22 |
| [2024](transcripts/2024/README.md) | [Official] 수학강사 김동환 | [고생했다 얘들아!! (2024 수능 수학 해설강의 전문항)](https://www.youtube.com/watch?v=dWmxWmWSeK4) | 2:15:21 | 22/22 |
| [2023](transcripts/2023/README.md) | 어피셜 수학 | [2023학년도 수능 수학 전문항 해설 (공통, 확통, 미적분, 기하)](https://www.youtube.com/watch?v=hnsh2xd2HSM) + [14번 보완 영상](https://www.youtube.com/watch?v=ePyZAt_sOr0) | 1:33:58 | 22/22 |
| [2023](transcripts/2023/README.md) | 김재연 수학 | [2023학년도 수능 - 공통 (22년 11월 시행) 전문항 해설... 기본에 충실한 쉬운 풀이, 친절한 설명...](https://www.youtube.com/watch?v=pF9lxqNlSik) | 1:12:58 | 22/22 |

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
