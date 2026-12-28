#!/usr/bin/env python3
"""FastAPI(ai_service) 자동 검사. 추가 설치 없이 python3만 있으면 된다.

사용법
  python3 ci/probe.py 28001 --mode dummy      # CI: 모델 없이 API 형식 검사
  python3 ci/probe.py 8001                    # EC2: 실제 모델(yolo)로 떴는지까지 검사
  python3 ci/probe.py 8001 --image a.jpg      # 내 사진으로 추론

모델이 없어도 서버는 더미 모드로 켜지고 /health와 /predict가 200을 준다.
그래서 200만 보지 않고 mode까지 확인한다. 기본값이 yolo라서,
--mode를 빼먹으면 더미 서버는 실패로 처리된다.

종료 코드: 0 = 통과, 1 = 실패
"""
import argparse
import json
import mimetypes
import struct
import sys
import time
import urllib.error
import urllib.request
import uuid
import zlib
from pathlib import Path


class ProbeError(Exception):
    """검사 실패"""


def check(ok, message):
    if not ok:
        raise ProbeError(message)


def make_png(width=1280, height=720):
    """검사용 단색 PNG를 만든다. 실제 김치 사진(NDA)을 저장소에 올리지 않기 위해서다."""
    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    row = b"\x00" + b"\xc8\xb4\x96" * width
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(row * height))
            + chunk(b"IEND", b""))


def request(url, data=None, headers=None, timeout=10):
    """(HTTP 상태 코드, JSON)을 돌려준다. 4xx, 5xx도 예외로 던지지 않는다."""
    req = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            status, body = res.status, res.read()
    except urllib.error.HTTPError as e:
        status, body = e.code, e.read()
    try:
        return status, json.loads(body)
    except ValueError:
        raise ProbeError(f"응답이 JSON이 아님 (HTTP {status}): {body[:200]!r}")


def post_file(url, name, content, content_type, timeout):
    """이미지 1장을 multipart/form-data의 file 필드로 보낸다 (Django가 보내는 방식과 같음)."""
    boundary = uuid.uuid4().hex
    body = (f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{name}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n").encode() + content + f"\r\n--{boundary}--\r\n".encode()
    headers = {"Content-Type": f"multipart/form-data; boundary={boundary}", "X-Job-Id": "probe"}
    return request(url, body, headers, timeout)


def wait_health(base, wait_sec):
    """서버가 켜질 때까지 기다린다. 모델 로딩 때문에 처음에는 연결이 안 될 수 있다."""
    deadline = time.monotonic() + wait_sec
    last = "응답 없음"
    while time.monotonic() < deadline:
        try:
            status, body = request(f"{base}/health", timeout=5)
            if status == 200:
                return body
            last = f"HTTP {status}"
        except (OSError, ProbeError) as e:
            last = str(e)
        time.sleep(2)
    raise ProbeError(f"{wait_sec}초 안에 서버가 준비되지 않음 (마지막 상태: {last})")


def check_detections(body):
    size = body["image_size"]
    for i, d in enumerate(body["detections"]):
        for key in ("class_id", "label", "confidence", "box"):
            check(key in d, f"detections[{i}]에 {key} 없음")
        check(0 <= d["confidence"] <= 1, f"detections[{i}] confidence 범위 오류: {d['confidence']}")
        check(len(d["box"]) == 4, f"detections[{i}] box는 값 4개여야 함: {d['box']}")
        x1, y1, x2, y2 = d["box"]
        check(0 <= x1 < x2 <= size["width"] and 0 <= y1 < y2 <= size["height"],
              f"detections[{i}] box가 이미지 밖: {d['box']}")


def main():
    parser = argparse.ArgumentParser(description="ai_service 자동 검사")
    parser.add_argument("port", type=int, help="접속할 포트 (CI 28001, EC2 8001)")
    parser.add_argument("--mode", choices=["yolo", "dummy"], default="yolo", help="기대하는 모드 (기본 yolo)")
    parser.add_argument("--image", type=Path, help="추론할 이미지. 없으면 검사용 이미지를 만든다")
    parser.add_argument("--wait", type=int, default=120, help="서버 준비를 기다리는 시간(초)")
    args = parser.parse_args()
    base = f"http://127.0.0.1:{args.port}"

    try:
        print(f"[1/3] GET /health (최대 {args.wait}초 대기)")
        health = wait_health(base, args.wait)
        check(health.get("status") == "ok", f"status가 ok가 아님: {health}")
        check(health.get("mode") == args.mode,
              f"mode가 {args.mode}여야 하는데 {health.get('mode')}임. "
              "yolo를 기대했다면 모델 파일 경로와 -v 연결을 확인")
        print(f"  통과: mode={health['mode']}, model_key={health.get('model_key')}")

        print("[2/3] POST /predict")
        if args.image:
            check(args.image.is_file(), f"이미지 없음: {args.image}")
            name, content = "probe" + args.image.suffix, args.image.read_bytes()
            content_type = mimetypes.guess_type(args.image.name)[0] or "application/octet-stream"
        else:
            name, content, content_type = "probe.png", make_png(), "image/png"
        status, body = post_file(f"{base}/predict", name, content, content_type, timeout=60)
        check(status == 200, f"HTTP {status}: {body}")
        for key in ("status", "model_key", "mode", "image_size", "detections", "inference_ms"):
            check(key in body, f"응답에 {key} 없음: {body}")
        check(body["mode"] == args.mode, f"추론 mode가 {body['mode']}임")
        check(isinstance(body["detections"], list), "detections가 목록이 아님")
        check_detections(body)
        print(f"  통과: 검출 {len(body['detections'])}건, 추론 {body['inference_ms']}ms")

        print("[3/3] 이미지가 아닌 파일은 400으로 거절하는지")
        status, body = post_file(f"{base}/predict", "bad.txt", b"not an image", "text/plain", timeout=30)
        code = body["error"].get("code") if isinstance(body.get("error"), dict) else None
        check(status == 400 and code == "NOT_IMAGE", f"400 NOT_IMAGE여야 하는데 HTTP {status}: {body}")
        print("  통과: 400 NOT_IMAGE")
    except (ProbeError, OSError, KeyError, TypeError, ValueError, AttributeError) as e:
        print(f"실패: {e or type(e).__name__}", file=sys.stderr)
        return 1
    print("모든 검사 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main())
