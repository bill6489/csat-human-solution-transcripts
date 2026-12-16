#!/usr/bin/env python3
"""Apify johnvc~YoutubeTranscripts 로 한국어 자막+메타데이터를 raw/ 에 저장한다.
토큰은 $APIFY_API_TOKEN 또는 ~/.config/apify/.env 에서 읽고 절대 출력하지 않는다.
사용: fetch_transcripts.py [video_id ...]   (인자 없으면 주력 10개, 이미 받은 파일은 건너뜀)"""
import json, os, pathlib, sys, urllib.request
ROOT = pathlib.Path(__file__).resolve().parent.parent
VIDEOS = {  # id: (year, lecturer_slug, primary)
 "8b6cVodSGmA": (2027, "eohfficial", True), "whL0yqwqOLI": (2027, "durundurun", True),
 "LMqpyIMOMqE": (2026, "eohfficial", True), "2Lvli76kn3k": (2026, "kim_donghwan", True),
 "LgyGhI8ye4c": (2025, "eohfficial", True), "pmywaoH6-0c": (2025, "kim_donghwan", True),
 "gdcisxia9ZM": (2024, "eohfficial", True), "dWmxWmWSeK4": (2024, "kim_donghwan", True),
 "hnsh2xd2HSM": (2023, "eohfficial", True), "pF9lxqNlSik": (2023, "kim_jaeyeon", True),
 "ePyZAt_sOr0": (2023, "eohfficial_q14", True),  # 본영상에 14번이 없어 설명란에 연결된 보완 영상
 "vOWlw27zF7I": (2027, "lee_youngwoo", False), "vT4_Zqhq_Co": (2025, "suchinam", False),
 "SSLOHo4x5CE": (2024, "byungho", False), "6zj2xivbLtY": (2023, "pattmath", False)}
API = "https://api.apify.com/v2/acts/johnvc~YoutubeTranscripts/run-sync-get-dataset-items?timeout=180"

def token():
    t = os.environ.get("APIFY_API_TOKEN")
    if not t:
        for line in (pathlib.Path.home() / ".config/apify/.env").read_text().splitlines():
            if line.startswith("APIFY_API_TOKEN="):
                t = line.split("=", 1)[1]
    if not t:
        sys.exit("APIFY_API_TOKEN 없음")
    return t.strip()

def path(v):
    y, s, _ = VIDEOS[v]
    return ROOT / "raw" / str(y) / f"{v}_{s}_raw.json"

def main():
    ids = sys.argv[1:] or [v for v, x in VIDEOS.items() if x[2]]
    for v in ids:
        p = path(v)
        if p.exists():
            print("skip", v); continue
        body = json.dumps({"youtube_url": [f"https://www.youtube.com/watch?v={v}"],
                           "languages": ["ko"], "include_metadata": True}).encode()
        req = urllib.request.Request(API, body, {"Authorization": "Bearer " + token(),
                                                 "Content-Type": "application/json"})
        try:
            data = urllib.request.urlopen(req, timeout=200).read()
            items = json.loads(data)
        except Exception as e:
            print("FAIL", v, type(e).__name__, e); continue
        if not any(i.get("timestamped") for i in items):
            print("NO-TRANSCRIPT", v, str(items)[:300]); continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)   # 응답 바이트 그대로 보존
        print("ok", v, len(data))

if __name__ == "__main__":
    main()
