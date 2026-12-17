# 새 서버로 이전하기
전사 결과, 원본 자막, 검증 기록, 하네스는 모두 이 저장소에 있다. **결과를 보기만 한다면 1번만 하면 된다.**

1. GitHub CLI 로그인 후 복제
   ```bash
   gh auth login
   gh repo clone bill6489/csat-human-solution-transcripts && cd csat-human-solution-transcripts
   python3 scripts/validate_repo.py      # "모든 검증 통과"가 나오면 정상
   ```
2. 전사를 더 추가하려면: `scripts/setup_server.sh` (기출 정본까지 다시 만들려면 `--exams`)
3. 안티그래비티(`agy`)와 클로드(`claude`)를 설치하고 각각 로그인
4. Apify 토큰을 `~/.config/apify/.env`에 `APIFY_API_TOKEN=...` 한 줄로 저장하고 `chmod 600` (저장소에 넣지 않는다)

## 실행 메모
- `WORKERS=2 harness/drive.sh [연도/강사 ...]` — 재실행하면 이어서 진행한다.
- 작업자 1개당 여유 메모리 약 0.5GB. 2GB 서버에서 3개로 돌리면 메모리 부족으로 강제 종료됐다.
- 새 영상 추가: `scripts/fetch_transcripts.py`의 `VIDEOS`와 `harness/segment.py`의 `V`에 등록한다.
- 이전 후에는 기존 서버의 토큰 파일과 로그인 정보를 지운다.
