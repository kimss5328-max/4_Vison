"""
Silver 정제 (07 문서 7-5 Lake 폴더 기준선)

lake/bronze/<YYYYMMDD>/*.jsonl  ──정리·검사──▶  lake/silver/<YYYYMMDD>/
                                                 ├ silver_inspection_events.parquet   추론 결과 1건 = 1행
                                                 ├ silver_detections.parquet          검출 이물 1개 = 1행
                                                 └ _manifest.json                     실행 기록 (행 수, 걸러낸 사유, 검증)

- Bronze 파일만 읽는다. 운영 DB는 읽지 않는다.
- 하는 일: 중복 제거(event_id, detection_id), 판정값 대문자 통일, 숫자 변환과 범위 확인,
  recorded_at → 한국 날짜(date_kst), 요청의 추론 시간(inference_ms) 붙이기, is_valid 확인
- 하지 않는 일: 판정 다시 하기(is_valid, decision은 Django가 정한 값 그대로), 집계(Mart의 일), Bronze 고치기
- 규칙에 맞지 않는 행은 버리고, 사유별 건수를 _manifest.json에 남긴다.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from django.conf import settings
from django.utils import timezone

from .bronze import BRONZE_ROOT, MANIFEST_NAME
from .mart import KST

SILVER_ROOT = Path(settings.BASE_DIR) / "lake" / "silver"     # .gitignore의 lake/ → GitHub에 안 올라감

DECISIONS = {"OK", "NG", "UNKNOWN"}

# 컬럼과 자료형을 고정한다 (행이 0개인 날도 같은 모양의 파일이 나오게)
EVENT_SCHEMA = pa.schema([
    ("event_id", pa.string()),
    ("job_id", pa.string()),
    ("model_id", pa.int64()),
    ("decision", pa.string()),
    ("threshold", pa.float64()),
    ("recorded_at", pa.timestamp("us", tz="UTC")),     # DB에 저장된 시각 그대로 (UTC)
    ("date_kst", pa.date32()),                         # recorded_at을 한국시간으로 바꾼 날짜
    ("inference_ms", pa.float64()),                    # 요청의 durations_ms.inference (없으면 비움)
])
DETECTION_SCHEMA = pa.schema([
    ("detection_id", pa.int64()),
    ("event_id", pa.string()),
    ("date_kst", pa.date32()),                         # 속한 추론 결과의 날짜
    ("class_id", pa.int64()),
    ("label", pa.string()),
    ("confidence", pa.float64()),
    ("box", pa.list_(pa.float64())),                   # [x1, y1, x2, y2] px
    ("is_valid", pa.bool_()),
])


class BronzeNotReady(Exception):
    """그 날짜의 Bronze가 없거나 끝나지 않았거나 검증에 실패했다"""


class SilverExists(Exception):
    """그 날짜의 Silver가 이미 있다"""


# =============================================================================
# 1. 읽기: Bronze JSONL을 한 줄씩 그대로 읽는다 (자료형을 추측하지 않는다)
# =============================================================================
def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _bronze_dir(bronze_root, day):
    return Path(bronze_root) / day.strftime("%Y%m%d")


def _check_bronze(bronze_root, day):
    """Bronze가 끝났고 검증을 통과했는지 확인하고 실행 기록을 돌려준다"""
    path = _bronze_dir(bronze_root, day) / MANIFEST_NAME
    if not path.exists():
        raise BronzeNotReady(f"{day}의 Bronze가 없습니다 (먼저 python manage.py build_bronze --date {day})")
    with path.open(encoding="utf-8") as f:
        manifest = json.load(f)
    if not manifest.get("passed"):
        raise BronzeNotReady(f"{day}의 Bronze가 검증에 실패한 상태입니다")
    return manifest


def _inference_by_job(bronze_root, day):
    """job_id → 추론 시간(ms). 자정을 걸친 요청이 있어서 전날 폴더도 있으면 함께 읽는다"""
    result = {}
    for d in (day - timedelta(days=1), day):
        path = _bronze_dir(bronze_root, d) / "bronze_jobs.jsonl"
        if not path.exists():
            continue
        for row in read_jsonl(path):
            durations = row.get("durations_ms") or {}
            value = durations.get("inference")
            if _is_number(value):
                result[row["job_id"]] = float(value)
    return result


# =============================================================================
# 2. 정리: 한 행씩 규칙을 확인한다. 통과하면 정리된 행, 아니면 걸러낸 사유를 돌려준다
# =============================================================================
def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _to_float(value):
    """숫자 또는 숫자 모양의 글자("0.5")를 float로. 안 되면 None"""
    if _is_number(value):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def _to_int(value):
    number = _to_float(value)
    return int(number) if number is not None and number == int(number) else None


def clean_event(row, day, inference_by_job):
    """추론 결과 1줄 → (정리된 행, None) 또는 (None, 걸러낸 사유)"""
    event_id, job_id = row.get("event_id"), row.get("job_id")
    if not event_id or not job_id:
        return None, "event_id 또는 job_id 없음"

    decision = str(row.get("decision", "")).strip().upper()
    if decision not in DECISIONS:
        return None, "decision이 OK·NG·UNKNOWN이 아님"

    threshold = _to_float(row.get("threshold"))
    if threshold is None or not 0 <= threshold <= 1:
        return None, "threshold가 0~1 숫자가 아님"

    try:
        recorded_at = datetime.fromisoformat(row["recorded_at"])
    except (KeyError, TypeError, ValueError):
        return None, "recorded_at을 시각으로 읽을 수 없음"
    if recorded_at.tzinfo is None:
        return None, "recorded_at에 시간대가 없음"
    date_kst = recorded_at.astimezone(KST).date()
    if date_kst != day:
        return None, "recorded_at이 이 날짜(KST)가 아님"

    return {
        "event_id": str(event_id),
        "job_id": str(job_id),
        "model_id": _to_int(row.get("model_id")),
        "decision": decision,
        "threshold": threshold,
        "recorded_at": recorded_at,
        "date_kst": date_kst,
        "inference_ms": inference_by_job.get(str(job_id)),
    }, None


def clean_detection(row, date_by_event):
    """검출 이물 1줄 → (정리된 행, None) 또는 (None, 걸러낸 사유)"""
    detection_id = _to_int(row.get("detection_id"))
    if detection_id is None:
        return None, "detection_id 없음"

    event_id = row.get("event_id")
    if event_id not in date_by_event:
        return None, "속한 추론 결과가 Silver에 없음"

    class_id = _to_int(row.get("class_id"))
    if class_id is None or not 0 <= class_id <= 6:
        return None, "class_id가 0~6 정수가 아님"

    confidence = _to_float(row.get("confidence"))
    if confidence is None or not 0 <= confidence <= 1:
        return None, "confidence가 0~1 숫자가 아님"

    if not isinstance(row.get("is_valid"), bool):
        return None, "is_valid가 참·거짓이 아님"

    box = row.get("box")
    if not (isinstance(box, list) and len(box) == 4 and all(_is_number(v) for v in box)):
        return None, "box가 숫자 4개가 아님"

    return {
        "detection_id": detection_id,
        "event_id": str(event_id),
        "date_kst": date_by_event[event_id],
        "class_id": class_id,
        "label": str(row.get("label", "")),
        "confidence": confidence,
        "box": [float(v) for v in box],
        "is_valid": row["is_valid"],           # Django가 정한 값 그대로. 다시 계산하지 않는다
    }, None


def _clean_all(rows, clean, key):
    """rows를 정리한다. 같은 key가 또 나오면 처음 것만 남긴다. (정리된 행들, 사유별 건수)"""
    kept, seen, rejected = [], set(), {}
    for row in rows:
        cleaned, reason = clean(row)
        if cleaned is not None and cleaned[key] in seen:
            cleaned, reason = None, f"{key} 중복"
        if cleaned is None:
            rejected[reason] = rejected.get(reason, 0) + 1
            continue
        seen.add(cleaned[key])
        kept.append(cleaned)
    return kept, rejected


# =============================================================================
# 3. 쓰기
# =============================================================================
def write_parquet(path, rows, schema):
    """다 쓴 뒤에 이름을 바꿔서, 쓰다 멈춘 파일이 남지 않게 한다"""
    tmp = path.with_name(path.name + ".tmp")
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), tmp)
    tmp.replace(path)


# =============================================================================
# 4. 실행: Bronze 하루치 읽기 → 정리 → Parquet 2개 저장 → 검증 → _manifest.json
# =============================================================================
def _check(name, expected, actual):
    return {"name": name, "expected": expected, "actual": actual,
            "result": "PASS" if expected == actual else "FAIL"}


def build_silver(day, bronze_root=BRONZE_ROOT, root=SILVER_ROOT, overwrite=False):
    """한국시간 day 하루치 Bronze를 정리해 Silver로 저장한다. 실행 기록(dict)을 돌려준다"""
    bronze_manifest = _check_bronze(bronze_root, day)
    bronze_dir = _bronze_dir(bronze_root, day)

    run_dir = Path(root) / day.strftime("%Y%m%d")
    if (run_dir / MANIFEST_NAME).exists() and not overwrite:
        raise SilverExists(f"{run_dir} 에 이미 Silver가 있습니다")
    run_dir.mkdir(parents=True, exist_ok=True)

    bronze_events = read_jsonl(bronze_dir / "bronze_events.jsonl")
    bronze_detections = read_jsonl(bronze_dir / "bronze_detections.jsonl")
    inference_by_job = _inference_by_job(bronze_root, day)

    events, rejected_events = _clean_all(
        bronze_events, lambda row: clean_event(row, day, inference_by_job), "event_id")
    date_by_event = {e["event_id"]: e["date_kst"] for e in events}
    detections, rejected_detections = _clean_all(
        bronze_detections, lambda row: clean_detection(row, date_by_event), "detection_id")

    event_path = run_dir / "silver_inspection_events.parquet"
    detection_path = run_dir / "silver_detections.parquet"
    write_parquet(event_path, events, EVENT_SCHEMA)
    write_parquet(detection_path, detections, DETECTION_SCHEMA)

    # 검증: 저장한 파일을 다시 읽어서 확인한다
    saved_events = pq.read_table(event_path)
    saved_detections = pq.read_table(detection_path)
    event_ids = saved_events.column("event_id").to_pylist()
    event_id_set = set(event_ids)
    checks = [
        _check("S1 Bronze 결과 줄 수 = Silver 행 수 + 걸러낸 수",
               len(bronze_events), saved_events.num_rows + sum(rejected_events.values())),
        _check("S2 Bronze 검출 줄 수 = Silver 행 수 + 걸러낸 수",
               len(bronze_detections), saved_detections.num_rows + sum(rejected_detections.values())),
        _check("S3 Silver 결과의 event_id 중복 수", 0, len(event_ids) - len(event_id_set)),
        _check("S4 Silver 결과의 date_kst가 이 날짜가 아닌 행 수", 0,
               sum(1 for d in saved_events.column("date_kst").to_pylist() if d != day)),
        _check("S5 속한 결과가 없는 Silver 검출 수", 0,
               sum(1 for e in saved_detections.column("event_id").to_pylist() if e not in event_id_set)),
    ]

    try:
        output_dir = str(run_dir.relative_to(settings.BASE_DIR))
    except ValueError:
        output_dir = str(run_dir)

    manifest = {
        "date": day.isoformat(),
        "generated_at": timezone.now().isoformat(),
        "source": bronze_manifest.get("output_dir", str(bronze_dir)),
        "output_dir": output_dir,
        "files": {
            "silver_inspection_events": {
                "file": event_path.name, "bronze_rows": len(bronze_events),
                "rows": saved_events.num_rows, "rejected": rejected_events,
            },
            "silver_detections": {
                "file": detection_path.name, "bronze_rows": len(bronze_detections),
                "rows": saved_detections.num_rows, "rejected": rejected_detections,
            },
        },
        "checks": checks,
        "passed": all(c["result"] == "PASS" for c in checks),
    }
    with (run_dir / MANIFEST_NAME).open("w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    return manifest