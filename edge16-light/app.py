"""Pi에서 약 1초마다 Django를 조회하고 웹 화면과 상태 API를 제공한다. (16-02 부록 A 기준)"""
import json, os, threading, time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen
from result_rules import classify

# (12/30) 81번 API 주소가 정해지면 JOBS_URL 환경변수로 바꾼다. 기본값은 교안 주소
URL = os.getenv("JOBS_URL", "http://127.0.0.1:18000/api/jobs/")
PAGE = Path(__file__).with_name("index.html")
KST = timezone(timedelta(hours=9))
lock = threading.Lock()
state = {}
last_poll = 0


def latest(data):
    # 강사 API는 최신순 배열을 반환한다. 한 번에 한 건만 검사한다.
    if not isinstance(data, list):
        raise ValueError("목록 형식 확인")
    return data[0] if data else None


def publish(status, detail, job=None):
    global state, last_poll
    job = job or {}
    row = dict(status=status, detail=detail, job_id=job.get("id"),
               sample=job.get("sample"), label=job.get("label") or job.get("decision"),   # (12/30) 우리는 decision만 줄 수 있음
               task=job.get("status"))
    with lock:
        last_poll = time.monotonic()
        if any(state.get(k) != v for k, v in row.items()):
            row["time"] = datetime.now(KST).strftime("%m/%d %H:%M:%S")
            state = row
            print(status, row["job_id"], detail, flush=True)


def watch():
    baseline, current, first = None, None, True
    since = 0
    while True:
        job = None
        try:
            request = Request(URL)
            if os.getenv("JOBS_TOKEN"):
                request.add_header("Authorization", "Bearer " + os.environ["JOBS_TOKEN"])
            with urlopen(request, timeout=3) as response:
                item = latest(json.load(response))
            if item is not None and (not isinstance(item, dict) or not item.get("id")):
                raise ValueError("검사 ID 확인")
            job = item
            jid = str(job["id"]) if job else None
            # 시작 또는 연결 복구 시 이전 이력을 새 검사로 표시하지 않는다.
            if first:
                baseline, first = jid, False
            if not job or jid == baseline:
                publish("WAITING", "PC에서 새 검사를 시작하세요.")
            else:
                if jid != current:
                    current, since = jid, time.monotonic()
                status, detail = classify(job)
                if status == "RUNNING" and time.monotonic() - since > 60:
                    status, detail = "ERROR", "60초 초과 · 작업 상태를 확인하세요."
                publish(status, detail, job)
        except (ValueError, TypeError, KeyError, AttributeError) as e:
            print(type(e).__name__, str(e)[:80], flush=True)
            publish("ERROR", "응답 형식 또는 판정값을 확인하세요.", job)
        except Exception as e:
            print(type(e).__name__, flush=True)
            first = True
            publish("ERROR", "Django 조회 실패 · SSH와 포트를 확인하세요.")
        time.sleep(1)


class Screen(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            body, mime = PAGE.read_bytes(), "text/html"
        elif self.path == "/api/status":
            with lock:
                result = state.copy()
                if time.monotonic() - last_poll > 6:
                    result = dict(status="ERROR", detail="조회 프로그램 응답 없음")
            body = json.dumps(result, ensure_ascii=False).encode()
            mime = "application/json"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    publish("START", "Django 연결 확인 중")
    with ThreadingHTTPServer(("127.0.0.1", 8080), Screen) as server:
        threading.Thread(target=watch, daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("신호등 서버 종료")
