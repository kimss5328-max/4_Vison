"""
검사 판정 로직 — 뷰(동기)와 Celery worker(비동기)가 함께 쓴다 (12/16 10회차)

views.py에 있던 함수를 그대로 옮겼다. 판정 규칙은 바꾸지 않았다.
- 기준: threshold_by_class에 있는 클래스는 그 값, 없으면 INSPECT_THRESHOLD (12/9 결정)
- 판정: 기준 통과 검출이 있으면 NG, 검출이 없으면 OK, 전부 기준 미만이면 UNKNOWN (08 API 4번)
"""

import mimetypes
from collections import Counter
from time import perf_counter

from django.core.files.uploadedfile import SimpleUploadedFile

from ai_gateway.services import ApiError

from .serializers import InferenceEventSerializer


def elapsed_ms(start):
    return round((perf_counter() - start) * 1000, 1)


def read_image_for_ai(image):
    """저장된 이미지 파일을 AI 서버로 보낼 수 있는 업로드 파일 형태로 만든다"""
    try:
        with image.file_path.open("rb") as f:
            content = f.read()
    except FileNotFoundError:
        raise ApiError(404, "IMAGE_NOT_FOUND", "이미지 파일이 서버에 없습니다")
    content_type = mimetypes.guess_type(image.original_name)[0] or "application/octet-stream"
    return SimpleUploadedFile(image.original_name, content, content_type=content_type)


def parse_detections(raw, threshold, threshold_by_class):
    """AI 서버 detections를 검사하고 is_valid를 붙인다. 형식이 틀리면 ValueError
    기준: threshold_by_class에 있는 클래스는 그 값, 없으면 threshold (12/9 결정)"""
    if not isinstance(raw, list):
        raise ValueError("detections가 목록이 아님")

    def is_number(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool)

    parsed = []
    for d in raw:
        box = d["box"]
        if not (isinstance(box, list) and len(box) == 4 and all(is_number(v) for v in box)):
            raise ValueError("box는 숫자 4개 [x1, y1, x2, y2]")
        class_id = int(d["class_id"])            # AI 서버 번호 그대로 (0~6은 DB CHECK가 확인)
        confidence = float(d["confidence"])
        parsed.append({
            "class_id": class_id,
            "label": str(d["label"])[:50],
            "confidence": confidence,
            "box": box,                          # 원본 픽셀 좌표 그대로
            "is_valid": confidence >= threshold_by_class.get(class_id, threshold),
        })
    return parsed


def decide(detections):
    """08 API 4번 7단계 판정 규칙"""
    if any(d["is_valid"] for d in detections):
        return "NG"        # 기준 통과 검출이 있으면 NG
    if not detections:
        return "OK"        # 검출이 없으면 OK
    return "UNKNOWN"       # 검출은 있지만 모두 기준 미만


def inspect_response(event, already_inspected):
    """inspect 응답 (201·200 형식 같음)
    class_all: 기준 넘은 개수(total) + 기준 미달 개수(below_threshold) + 판정별 문구 (12/15 U-11)"""
    data = {"already_inspected": already_inspected}
    data.update(InferenceEventSerializer(event).data)

    valid = [d for d in data["detections"] if d["is_valid"]]
    counts = Counter((d["class_id"], d["label"]) for d in valid)
    data["class_list"] = [
        {"class_id": class_id, "label": label, "count": n}
        for (class_id, label), n in sorted(counts.items())
    ]
    total = len(valid)
    below = len(data["detections"]) - total     # 0.10 이상 ~ 기준 미만 (화면에는 회색 점선) (12/15)
    if total:                                    # NG
        message = f"이물 {total}개가 검출되었습니다"
        if below:
            message += f" (기준 미달 {below}개)"
    elif below:                                  # UNKNOWN
        message = f"기준 미달 검출 {below}개 — 확인이 필요합니다"
    else:                                        # OK
        message = "이물이 없습니다"
    data["class_all"] = {"total": total, "below_threshold": below, "message": message}
    return data


def mark_failed(job, durations):
    job.status = "FAILED"
    job.durations_ms = durations
    job.save(update_fields=["status", "durations_ms"])