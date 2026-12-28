"""FastAPI 서버와 AI 추론이 정상 동작하는지 자동으로 검사한다. (14회차 CI)

사용법:  python3 ci/probe.py <포트>
예시:    python3 ci/probe.py 28001      # 로컬 Docker 검증
         python3 probe.py 8001         # EC2 안에서 검증

종료 코드 0이면 모든 검사 통과, 0이 아니면 실패다.
GitHub Actions는 이 종료 코드를 보고 배포 여부를 결정한다.

모델 가중치(.pt)는 NDA 자료라 저장소에 없다.
따라서 서버는 "더미 모드"로 뜨고, 이 검사는 HTTP 상태 코드와 응답 형식만 본다.
"""

import base64
import json
import sys
import time
from http.client import HTTPConnection

# 검사용 이미지 (64x64 JPEG). 김치 사진은 NDA 자료라 쓰지 않는다.
# cv2.imdecode가 읽을 수 있는 이미지면 되므로 단색 이미지를 코드에 넣어 둔다.
TEST_JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAA0JCgsKCA0LCgsODg0PEyAVExISEyccHhcgLikx"
    "MC4pLSwzOko+MzZGNywtQFdBRkxOUlNSMj5aYVpQYEpRUk//2wBDAQ4ODhMREyYVFSZPNS01"
    "T09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT0//wAAR"
    "CABAAEADASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAA"
    "AgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkK"
    "FhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWG"
    "h4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl"
    "5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREA"
    "AgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYk"
    "NOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOE"
    "hYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk"
    "5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwCrRRRXEcwUUUUAFFFFABRRRQAUUUUAFFFF"
    "ABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQAUUUUAFFFFABRRRQB//9k="
)

BOUNDARY = "----kimchiProbeBoundary"


def multipart(data, filename="probe.jpg", content_type="image/jpeg"):
    """FastAPI의 UploadFile이 읽을 수 있는 multipart/form-data 본문을 만든다.
    필드 이름은 ai_service/main.py의 predict(file: UploadFile)과 같아야 한다."""
    head = (
        f"--{BOUNDARY}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode()
    tail = f"\r\n--{BOUNDARY}--\r\n".encode()
    return head + data + tail


def request(port, method, path, body=None):
    """서버에 요청을 보내고 (상태코드, 본문)을 돌려준다."""
    conn = HTTPConnection("127.0.0.1", port, timeout=30)
    headers = {}
    if body is not None:
        headers["Content-Type"] = f"multipart/form-data; boundary={BOUNDARY}"
    try:
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        return response.status, response.read()
    finally:
        conn.close()


def wait_health(port, limit=120):
    """서버가 뜰 때까지 기다린다. 첫 실행은 모델 로딩 때문에 시간이 걸릴 수 있다."""
    print(f"[1/4] GET /health 준비 대기 (최대 {limit}초)")
    deadline = time.monotonic() + limit
    last = ""
    while time.monotonic() < deadline:
        try:
            status, body = request(port, "GET", "/health")
            if status == 200:
                info = json.loads(body)
                print(f"[통과] /health HTTP 200, mode={info.get('mode')}")
                return info
            last = f"HTTP {status}"
        except Exception as error:
            last = type(error).__name__
        time.sleep(1)
    print(f"[실패] /health 응답 없음 ({last})")
    return None


def check_predict(port):
    """정상 이미지를 보내 추론 API가 200을 돌려주는지 본다."""
    print("[2/4] POST /predict (검사용 이미지)")
    status, body = request(port, "POST", "/predict", multipart(TEST_JPEG))
    if status != 200:
        print(f"[실패] /predict HTTP {status} — {body[:200]!r}")
        return False
    result = json.loads(body)
    if result.get("status") != "ok" or "detections" not in result:
        print(f"[실패] /predict 응답 형식이 다름 — {result}")
        return False
    print(
        f"[통과] /predict HTTP 200, mode={result.get('mode', 'real')}, "
        f"model_key={result.get('model_key')}, "
        f"검출 {len(result['detections'])}건, "
        f"추론 {result.get('inference_ms')} ms"
    )
    return True


def check_empty(port):
    """빈 파일을 보내면 400 FILE_REQUIRED가 나와야 한다."""
    print("[3/4] POST /predict (빈 파일)")
    status, body = request(port, "POST", "/predict", multipart(b""))
    code = json.loads(body).get("error", {}).get("code") if body else None
    if status == 400 and code == "FILE_REQUIRED":
        print("[통과] 빈 파일 거부 HTTP 400, FILE_REQUIRED")
        return True
    print(f"[실패] 빈 파일 처리 — HTTP {status}, code={code}")
    return False


def check_not_image(port):
    """이미지가 아닌 파일을 보내면 400 NOT_IMAGE가 나와야 한다."""
    print("[4/4] POST /predict (이미지가 아닌 파일)")
    body_in = multipart(b"this is not an image", "probe.txt", "text/plain")
    status, body = request(port, "POST", "/predict", body_in)
    code = json.loads(body).get("error", {}).get("code") if body else None
    if status == 400 and code == "NOT_IMAGE":
        print("[통과] 비이미지 거부 HTTP 400, NOT_IMAGE")
        return True
    print(f"[실패] 비이미지 처리 — HTTP {status}, code={code}")
    return False


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 28001
    print(f"=== FastAPI 자동 검사 시작 (127.0.0.1:{port}) ===")

    if wait_health(port) is None:
        return 1

    results = [check_predict(port), check_empty(port), check_not_image(port)]

    if all(results):
        print("=== 전체 통과 ===")
        return 0
    print(f"=== 실패 {results.count(False)}건 ===")
    return 1


if __name__ == "__main__":
    sys.exit(main())