"""
Bronze 내보내기 (07 문서 7-5 Lake 폴더 기준선)

운영 DB  ──하루치 그대로──▶  lake/bronze/<YYYYMMDD>/
                              ├ bronze_uploads.jsonl      업로드한 이미지 1장 = 1줄
                              ├ bronze_jobs.jsonl         추론 요청 1회 = 1줄 (끝난 요청만)
                              ├ bronze_events.jsonl       추론 결과 1건 = 1줄
                              ├ bronze_detections.jsonl   검출 이물 1개 = 1줄
                              └ _manifest.json            실행 기록 (줄 수, 검증 결과)

- 원본 보존이 목적이다. 값을 고치거나 계산하지 않는다 (시각도 DB에 저장된 UTC 그대로).
  정리는 Silver에서 한다.
- 날짜는 한국시간(Asia/Seoul) 하루다. 파일마다 기준 시각이 다르다.
    uploads: uploaded_at / jobs: created_at / events·detections: recorded_at
- 만든 파일은 고치지 않는다. 같은 날짜 폴더가 이미 있으면 거부한다 (overwrite=True일 때만 다시 만든다).
- 이미지 파일은 복사하지 않는다. media/ 기준 경로(file_path)만 적는다.
"""

import json
import uuid
from datetime import datetime
from datetime import timezone as dt_timezone
from pathlib import Path

from django.conf import settings
from django.db.models import F, Q
from django.utils import timezone

from .mart import kst_range
from .models import DetectionResult, InferenceEvent, InspectionJob, UploadedImage

BRONZE_ROOT = Path(settings.BASE_DIR) / "lake" / "bronze"     # .gitignore의 lake/ → GitHub에 안 올라감
MANIFEST_NAME = "_manifest.json"


# 파일에 적는 키와 순서 (05 문서 컬럼명과 같게, PK만 <테이블>_id로 적는다)
# UPLOAD_COLUMNS = ["image_id", "user_id", "device_id", "folder_name", "original_name", "file_path", "uploaded_at"]  [12/10 Device 삭제]
UPLOAD_COLUMNS = ["image_id", "user_id", "folder_name", "original_name", "file_path", "uploaded_at"]
JOB_COLUMNS = ["job_id", "request_id", "user_id", "image_id", "status", "durations_ms", "created_at"]
EVENT_COLUMNS = ["event_id", "job_id", "model_id", "decision", "threshold", "recorded_at"]
DETECTION_COLUMNS = ["detection_id", "event_id", "class_id", "label", "confidence", "box", "is_valid"]


def _ordered(rows, columns):
    """키 순서를 정해진 대로 맞춘다 (값은 그대로). 한 행씩 넘겨준다 (전부 메모리에 올리지 않는다)"""
    return ({key: row[key] for key in columns} for row in rows)


# =============================================================================
# 1. 읽기: 테이블마다 그날 행을 DB 값 그대로 꺼낸다
# =============================================================================
def upload_rows(lo, hi):
    """bronze_uploads: 그날 업로드한 이미지"""
    rows = (
        UploadedImage.objects.filter(uploaded_at__gte=lo, uploaded_at__lt=hi)
        .order_by("id")
        # .values("user_id", "device_id", "folder_name", ...)  [12/10 Device 삭제]

        .values("user_id", "folder_name", "original_name", "file_path", "uploaded_at",
                image_id=F("pk"))
        .iterator()
    )
    return _ordered(rows, UPLOAD_COLUMNS)


def job_rows(lo, hi):
    """bronze_jobs: 그날 들어온 추론 요청 중 끝난 것 (SUCCESS, FAILED). PENDING은 아직 바뀔 수 있어서 뺀다"""
    rows = (
        InspectionJob.objects.filter(
            Q(created_at__gte=lo, created_at__lt=hi)                       # 그날 들어온 요청
            | Q(inferenceevent__recorded_at__gte=lo,                       # 또는 그날 결과가 기록된 요청 (B-2)
                inferenceevent__recorded_at__lt=hi),
            status__in=["SUCCESS", "FAILED"],
        )
        .distinct()
        .order_by("created_at", "id")
        .values("request_id", "user_id", "image_id", "status", "durations_ms", "created_at",
                job_id=F("pk"))
        .iterator()
    )
    return _ordered(rows, JOB_COLUMNS)


def event_rows(lo, hi):
    """bronze_events: 그날 기록된 추론 결과"""
    rows = (
        InferenceEvent.objects.filter(recorded_at__gte=lo, recorded_at__lt=hi)
        .order_by("id")
        .values("event_id", "job_id", "decision", "threshold", "recorded_at",
                model_id=F("ai_model_id"))
        .iterator()
    )
    return _ordered(rows, EVENT_COLUMNS)


def detection_rows(lo, hi):
    """bronze_detections: 그날 기록된 추론 결과에 속한 검출 이물"""
    rows = (
        DetectionResult.objects.filter(
            inference_event__recorded_at__gte=lo, inference_event__recorded_at__lt=hi
        )
        .order_by("id")
        .values("class_id", "label", "confidence", "box", "is_valid",
                detection_id=F("pk"), event_id=F("inference_event__event_id"))
        .iterator()
    )
    return _ordered(rows, DETECTION_COLUMNS)


TABLES = [
    # (파일 이름, 읽는 함수, DB에서 같은 조건으로 세는 함수)
    ("bronze_uploads", upload_rows,
     lambda lo, hi: UploadedImage.objects.filter(uploaded_at__gte=lo, uploaded_at__lt=hi).count()),
    ("bronze_jobs", job_rows,
     lambda lo, hi: InspectionJob.objects.filter(
         Q(created_at__gte=lo, created_at__lt=hi)
         | Q(inferenceevent__recorded_at__gte=lo, inferenceevent__recorded_at__lt=hi),
         status__in=["SUCCESS", "FAILED"]).distinct().count()),
    ("bronze_events", event_rows,
     lambda lo, hi: InferenceEvent.objects.filter(recorded_at__gte=lo, recorded_at__lt=hi).count()),
    ("bronze_detections", detection_rows,
     lambda lo, hi: DetectionResult.objects.filter(
         inference_event__recorded_at__gte=lo, inference_event__recorded_at__lt=hi).count()),
]


# =============================================================================
# 2. 쓰기: 한 행 = 한 줄 (JSONL)
# =============================================================================
def _to_json(value):
    """JSON이 모르는 자료형을 글자로 바꾼다. 시각은 DB에 저장된 UTC 그대로 적는다"""
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    raise TypeError(f"JSON으로 바꿀 수 없는 값: {value!r}")


def write_jsonl(path, rows):
    """rows를 한 줄에 하나씩 쓰고 쓴 줄 수를 돌려준다.
    다 쓴 뒤에 이름을 바꿔서, 쓰다 멈춘 파일이 남지 않게 한다"""
    tmp = path.with_name(path.name + ".tmp")
    written = 0
    with tmp.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, default=_to_json) + "\n")
            written += 1
    tmp.replace(path)
    return written


def count_lines(path):
    with path.open(encoding="utf-8") as f:
        return sum(1 for _ in f)


# =============================================================================
# 3. 실행: 하루치 읽기 → 파일 4개 저장 → 검증 → _manifest.json
# =============================================================================
class BronzeExists(Exception):
    """그 날짜의 Bronze가 이미 있다 (만든 파일은 고치지 않는다)"""


def build_bronze(day, root=BRONZE_ROOT, overwrite=False):
    """한국시간 day 하루치를 내보낸다. 실행 기록(dict)을 돌려준다"""
    run_dir = Path(root) / day.strftime("%Y%m%d")
    if (run_dir / MANIFEST_NAME).exists() and not overwrite:
        raise BronzeExists(f"{run_dir} 에 이미 Bronze가 있습니다")
    run_dir.mkdir(parents=True, exist_ok=True)

    lo, hi = kst_range(day, day)
    files = {}
    checks = []
    for name, read, count_in_db in TABLES:
        path = run_dir / f"{name}.jsonl"
        written = write_jsonl(path, read(lo, hi))
        in_file = count_lines(path)          # 저장한 파일을 다시 읽은 줄 수
        in_db = count_in_db(lo, hi)          # 같은 조건으로 DB에서 다시 센 행 수
        files[name] = {"file": path.name, "rows": written}
        checks.append({
            "name": f"{name}: DB 행 수 = 파일 줄 수",
            "expected": in_db,
            "actual": in_file,
            "result": "PASS" if in_db == in_file == written else "FAIL",
        })

    try:
        output_dir = str(run_dir.relative_to(settings.BASE_DIR))
    except ValueError:
        output_dir = str(run_dir)

    manifest = {
        "date": day.isoformat(),                       # 한국시간 날짜
        "range_utc": [lo.astimezone(dt_timezone.utc).isoformat(), hi.astimezone(dt_timezone.utc).isoformat()],
        "generated_at": timezone.now().isoformat(),
        "source": "operational_db",
        "output_dir": output_dir,
        "files": files,
        "checks": checks,
        "passed": all(c["result"] == "PASS" for c in checks),
    }
    with (run_dir / MANIFEST_NAME).open("w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    return manifest