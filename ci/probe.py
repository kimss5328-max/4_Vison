"""AI 서버(ai_service) 단독 검사 — CI와 EC2에서 같은 파일을 쓴다 (14회차 STEP 4-5)

사용법:  python3 ci/probe.py 포트 [--mode dummy|yolo]
  CI   :  python3 ci/probe.py 28001 --mode dummy   # 모델(.pt, NDA)이 없으므로 API 형식만 검사
  EC2  :  python3 probe.py 8001 --mode yolo        # 모델을 연결했으면 실제 추론까지 검사

왜 --mode가 필요한가: 모델이 없어도 서버는 200을 돌려주고 가짜(dummy) 결과를 준다.
기대한 mode와 다르면 실패시켜, 가짜 결과를 정상 배포로 착각하지 않게 한다.

종료 코드: 0 = 통과, 1 = 실패 (GitHub Actions는 1이면 그 자리에서 멈춘다)
추가 설치 없음 (파이썬 기본 라이브러리만 사용)
"""

import argparse
import json
import struct
import sys
import time
import urllib.error
import urllib.request
import uuid
import zlib

HOST = "127.0.0.1"
READY_TIMEOUT = 180     # 서버가 준비될 때까지 최대 대기(초). torch import와 모델 로딩 시간을 포함한다
PREDICT_TIMEOUT = 60    # 추론 1건 최대 대기(초). 느린 EC2 CPU를 고려해 넉넉히 둔다
WIDTH, HEIGHT = 320, 240


class ProbeError(Exception):
    """검사 실패. 메시지만 출력하고 종료 코드 1로 끝낸다"""


def check(condition, message):
    if not condition:
        raise ProbeError(message)


def make_png(width, height):
    """시험용 이미지를 코드로 만든다. 김치 사진은 NDA라 저장소에 넣을 수 없다."""
    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    # 줄마다 필터 바이트(0) + RGB 픽셀. 가로로 색이 조금씩 변하는 그림
    row = b"\x00" + bytes(v for x in range(width) for v in (x * 255 // width, 120, 80))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(row * height))
            + chunk(b"IEND", b""))


def call(url, data=None, headers=None, timeout=5):
    """(HTTP 상태 코드, JSON)을 돌려준다. 400·500도 예외가 아니라 결과로 받는다"""
    request = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status, body = response.status, response.read()
    except urllib.error.HTTPError as e:
        status, body = e.code, e.read()
    try:
        return status, json.loads(body)
    except ValueError:
        raise ProbeError(f"JSON이 아닌 응답입니다 (HTTP {status})")


def post_file(url, filename, content, content_type):
    """Django(ai_gateway)와 같은 방식: multipart의 file 필드 + X-Job-Id 헤더"""
    boundary = uuid.uuid4().hex
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n").encode() + content + f"\r\n--{boundary}--\r\n".encode()
    headers = {"Content-Type": f"multipart/form-data; boundary={boundary}", "X-Job-Id": f"probe-{boundary[:8]}"}
    return call(url, body, headers, PREDICT_TIMEOUT)


def wait_health(base):
    """/health가 200을 줄 때까지 기다린다"""
    deadline = time.monotonic() + READY_TIMEOUT
    while True:
        try:
            status, body = call(f"{base}/health")
            if status == 200:
                return body
            reason = f"HTTP {status}"
        except (OSError, ProbeError) as e:   # 아직 포트가 안 열림, 연결 끊김 등
            reason = str(e)
        check(time.monotonic() < deadline, f"/health가 {READY_TIMEOUT}초 안에 준비되지 않았습니다 ({reason})")
        time.sleep(2)


def check_detection(d):
    """검출 1건의 형식: Django가 DB에 저장할 때 쓰는 필드"""
    check({"class_id", "label", "confidence", "box"} <= d.keys(), f"검출 필드가 빠졌습니다: {d}")
    check(0 <= d["confidence"] <= 1, f"confidence 범위 오류: {d}")
    check(len(d["box"]) == 4, f"box는 숫자 4개여야 합니다: {d}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("port", type=int)
    parser.add_argument("--mode", choices=["dummy", "yolo"], required=True, help="기대하는 AI 모드")
    args = parser.parse_args()
    base = f"http://{HOST}:{args.port}"

    print(f"[1/3] GET /health 준비 대기 (최대 {READY_TIMEOUT}초)")
    health = wait_health(base)
    check(health.get("status") == "ok", f"/health status가 ok가 아닙니다: {health}")
    check(health.get("mode") == args.mode, f"mode가 {health.get('mode')}입니다. 기대값: {args.mode}")
    print(f"[통과] mode={health['mode']}, model_key={health.get('model_key')}")

    print("[2/3] POST /predict (코드로 만든 시험 이미지)")
    status, result = post_file(f"{base}/predict", "probe.png", make_png(WIDTH, HEIGHT), "image/png")
    check(status == 200, f"/predict HTTP {status}: {result}")
    missing = {"status", "model_key", "mode", "image_size", "detections", "inference_ms"} - result.keys()
    check(not missing, f"응답 필드가 빠졌습니다: {sorted(missing)}")
    check(result["mode"] == args.mode, f"/predict mode가 {result['mode']}입니다")
    check(result["image_size"] == {"width": WIDTH, "height": HEIGHT}, f"image_size 오류: {result['image_size']}")
    for d in result["detections"]:
        check_detection(d)
    note = "가짜 고정값 (실제 추론 아님)" if args.mode == "dummy" else f"추론 {result['inference_ms']} ms"
    print(f"[통과] HTTP 200, 검출 {len(result['detections'])}건, {note}")

    print("[3/3] POST /predict (이미지가 아닌 파일 → 400이어야 함)")
    status, result = post_file(f"{base}/predict", "bad.txt", b"not an image", "text/plain")
    code = (result.get("error") or {}).get("code")
    check(status == 400 and code == "NOT_IMAGE", f"HTTP {status}, code={code}. 기대값: 400 NOT_IMAGE")
    print("[통과] HTTP 400, code=NOT_IMAGE")

    print(f"검사 통과 (mode={args.mode})")


if __name__ == "__main__":
    try:
        main()
    except (ProbeError, OSError) as e:
        print(f"[실패] {e}", file=sys.stderr)
        sys.exit(1)
