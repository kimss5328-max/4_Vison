"""smoke_test.py·load_test.py가 같이 쓰는 부분 (12/17, 모니터링 계획 4절 시안)

- 화면과 같은 길로 들어간다: 세션 + CSRF, 실행할 때마다 새로 로그인
- 비밀번호는 환경변수로 받는다 (코드·Git에 넣지 않음)
- 사진 이름 앞에 실행 번호를 붙여 "이미 검사함"(200)을 피한다
"""

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

BASE_URL = os.getenv("KIMCHI_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
AI_URL = os.getenv("KIMCHI_AI_URL", "http://127.0.0.1:8001").rstrip("/")
USERNAME = os.getenv("KIMCHI_TEST_USER")
PASSWORD = os.getenv("KIMCHI_TEST_PASSWORD")

POLL_INTERVAL = 1.0      # 화면과 같은 1초 간격
POLL_TIMEOUT = 60.0      # 화면과 같은 60초 제한
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def stop(message):
    print(f"\n[중단] {message}")
    sys.exit(1)


def check_env():
    if not USERNAME or not PASSWORD:
        stop(
            "환경변수가 없습니다.\n"
            "  export KIMCHI_TEST_USER=아이디\n"
            "  export KIMCHI_TEST_PASSWORD=비밀번호"
        )


def check_ai_mode():
    """더미 모드면 멈춘다 — 가짜 박스·가짜 시간이 SUCCESS로 저장된 적이 있다 (12/16)"""
    try:
        res = requests.get(f"{AI_URL}/health", timeout=5)
        body = res.json()
    except Exception as e:
        stop(f"AI 서버({AI_URL})에 연결할 수 없습니다: {e}")
        return
    mode = body.get("mode")
    if mode != "yolo":
        stop(f"AI 서버가 '{mode}' 모드입니다. KIMCHI_MODEL_PATH를 확인하세요. (측정값이 가짜가 됩니다)")
    print(f"AI 서버 확인: mode={mode} device={body.get('device')} model={body.get('model_key')}")


def login():
    """세션 + CSRF — 화면과 같은 방식. 세션 10분 만료를 피하려고 실행마다 새로 로그인"""
    s = requests.Session()
    s.get(f"{BASE_URL}/inspector/", timeout=10)          # csrftoken 쿠키 받기
    token = s.cookies.get("csrftoken")
    s.headers.update({"X-CSRFToken": token, "Referer": BASE_URL})
    res = s.post(
        f"{BASE_URL}/accounts/login/",
        json={"username": USERNAME, "password": PASSWORD},
        timeout=10,
    )
    if res.status_code != 200:
        stop(f"로그인 실패 ({res.status_code}): {res.text[:200]}")
    s.headers.update({"X-CSRFToken": s.cookies.get("csrftoken", token)})   # 로그인하면 토큰이 바뀐다
    print(f"로그인: {res.json().get('username')}")
    return s


def pick_images(folder, count):
    paths = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in IMAGE_EXT)
    if not paths:
        stop(f"사진이 없습니다: {folder}")
    if count > len(paths):
        print(f"사진 {len(paths)}장뿐이라 이름을 여러 벌로 만들어 {count}건을 맞춥니다.")
    return [paths[i % len(paths)] for i in range(count)]


def upload(session, paths, run_tag):
    """실행 번호를 붙여 올린다 — 같은 이름은 저장을 건너뛰므로 (12/15)"""
    files, used = [], set()
    for i, p in enumerate(paths, start=1):
        name = f"{run_tag}_{i:03d}_{p.name}"
        if name in used:
            continue
        used.add(name)
        files.append(("images", (name, p.read_bytes(), "image/jpeg")))

    res = session.post(
        f"{BASE_URL}/inspector/images/",
        files=files,
        data={"folder_name": run_tag},
        timeout=120,
    )
    if res.status_code not in (200, 201):
        stop(f"업로드 실패 ({res.status_code}): {res.text[:300]}")
    body = res.json()
    if body.get("skipped"):
        stop(f"건너뛴 사진이 {body['skipped']}장 있습니다. 실행 번호가 겹쳤습니다.")
    images = body.get("images", [])
    print(f"업로드: {len(images)}장 (폴더 {run_tag})")
    return images


def accept(session, image_id):
    """검사 접수 — 202가 정상. 200이면 이미 검사한 사진, 503이면 큐 사용 불가"""
    started = time.perf_counter()
    try:
        res = session.post(
            f"{BASE_URL}/inspector/inspect/",
            json={"image_id": image_id},
            timeout=30,
        )
    except requests.RequestException as e:          # 접수가 응답하지 않음 (12/17 redis-down에서 발견)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
        return 0, {"error": {"code": "NO_RESPONSE", "message": str(e)[:200]}}, elapsed_ms
    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    try:
        body = res.json()
    except ValueError:
        body = {"raw": res.text[:300]}
    return res.status_code, body, elapsed_ms


def poll(session, job_id, timeout=POLL_TIMEOUT):
    """1초마다 조회 — 화면과 같다. 끝 상태(SUCCESS·FAILED)나 시간 초과까지"""
    started = time.perf_counter()
    while time.perf_counter() - started < timeout:
        res = session.get(f"{BASE_URL}/inspector/inspect/{job_id}/", timeout=15)
        body = res.json()
        status = body.get("status")
        if status in ("SUCCESS", "FAILED"):
            return status, body, round((time.perf_counter() - started) * 1000, 1)
        time.sleep(POLL_INTERVAL)
    return "TIMEOUT", {}, round((time.perf_counter() - started) * 1000, 1)


def ask(message):
    """컨테이너를 끄고 켜는 건 사람이 직접 — 스크립트가 Docker를 다루지 않는다 (수업자료 원칙)"""
    print("\n" + "─" * 60)
    print(f"  {message}")
    print("  끝나면 Enter를 누르세요.")
    print("─" * 60)
    input()
    return datetime.now().isoformat(timespec="seconds")


def save_results(name, payload):
    RESULTS_DIR.mkdir(exist_ok=True)
    path = RESULTS_DIR / f"{datetime.now():%Y%m%d_%H%M%S}_{name}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n결과 저장: {path}")
    return path


def run_tag(prefix):
    return f"{prefix}{datetime.now():%m%d%H%M%S}"
