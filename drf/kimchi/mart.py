"""
Mart 집계 (05 문서 5-4·5-5·5-6, 작업표 16·17번)

운영 DB(PostgreSQL)  ──집계──▶  Mart 2종  ──저장──▶  lake/mart/<실행시각>/
                                  ├ daily_inspection_summary  (날짜 1행)
                                  └ daily_defect_summary      (날짜 + 클래스 1행)

- Bronze·Silver 계층은 보류 상태라 지금은 운영 DB에서 바로 집계한다.
  Silver가 생기면 inspection_summary / defect_summary가 Silver Parquet를 읽도록만 바꾼다.
- 날짜는 recorded_at을 한국시간(Asia/Seoul)으로 바꾼 날짜다.
- dashboard_stats(views.py)도 같은 함수를 쓴다 → 화면 숫자와 Mart 숫자가 항상 같다.
"""

from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from django.conf import settings
from django.db.models import Avg, Count, FloatField, Q
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Cast, TruncDate
from django.utils import timezone

from .models import DetectionResult, InferenceEvent, InspectionJob, MartSnapshot

KST = ZoneInfo("Asia/Seoul")
MART_ROOT = Path(settings.BASE_DIR) / "lake" / "mart"     # .gitignore의 lake/ → GitHub에 안 올라감

INSPECTION_COLUMNS = ["date", "ok_count", "ng_count", "unknown_count", "total_count", "avg_inference_ms"]
DEFECT_COLUMNS = ["date", "class_id", "label", "detect_count"]


# =============================================================================
# 1. 집계 (05 문서 5-6 Lakehouse → Mart 매핑)
# =============================================================================
def kst_range(start, end):
    """KST 날짜 start ~ end를 시각 범위 [start 00:00, end+1 00:00)로"""
    return (
        datetime.combine(start, time.min, tzinfo=KST),
        datetime.combine(end + timedelta(days=1), time.min, tzinfo=KST),
    )


def inspection_summary(start, end):
    """daily_inspection_summary: 날짜(KST)별 OK·NG·UNKNOWN 수, 전체 수, 평균 추론 시간"""
    lo, hi = kst_range(start, end)
    events = (
        InferenceEvent.objects.filter(recorded_at__gte=lo, recorded_at__lt=hi)
        .annotate(day=TruncDate("recorded_at", tzinfo=KST))
    )

    counts = {}
    for row in events.values("day", "decision").annotate(n=Count("id")):
        counts.setdefault(row["day"], {})[row["decision"]] = row["n"]

    avgs = {
        row["day"]: row["avg"]
        for row in events.values("day").annotate(
            avg=Avg(Cast(KeyTextTransform("inference", "job__durations_ms"), FloatField()))
        )
    }

    rows = []
    day = start
    while day <= end:  # 데이터가 없는 날은 0으로 채운다
        c = counts.get(day, {})
        ok, ng, unknown = c.get("OK", 0), c.get("NG", 0), c.get("UNKNOWN", 0)
        avg = avgs.get(day)
        rows.append({
            "date": day.isoformat(),
            "ok_count": ok,
            "ng_count": ng,
            "unknown_count": unknown,
            "total_count": ok + ng + unknown,
            "avg_inference_ms": round(avg, 1) if avg is not None else None,
        })
        day += timedelta(days=1)
    return rows


def defect_summary(start, end):
    """daily_defect_summary: 날짜(KST) + 클래스별 is_valid=True 검출 수"""
    lo, hi = kst_range(start, end)
    rows = (
        DetectionResult.objects.filter(
            is_valid=True,
            inference_event__recorded_at__gte=lo,
            inference_event__recorded_at__lt=hi,
        )
        .annotate(day=TruncDate("inference_event__recorded_at", tzinfo=KST))
        .values("day", "class_id", "label")
        .annotate(detect_count=Count("id"))
        .order_by("day", "class_id")
    )
    return [
        {"date": r["day"].isoformat(), "class_id": r["class_id"], "label": r["label"],
         "detect_count": r["detect_count"]}
        for r in rows
    ]


# =============================================================================
# 2. 검증 (Step 7 검증 항목 V1~V7)
# =============================================================================
def _check(check_id, name, expected, actual, skip_reason=None):
    if skip_reason:
        return {"id": check_id, "name": name, "result": "SKIP", "reason": skip_reason}
    return {"id": check_id, "name": name, "expected": expected, "actual": actual,
            "result": "PASS" if expected == actual else "FAIL"}


def verify(start, end, inspection_df, defect_df, inspection_file, defect_file):
    lo, hi = kst_range(start, end)
    source_count = InferenceEvent.objects.filter(recorded_at__gte=lo, recorded_at__lt=hi).count()
    valid_count = DetectionResult.objects.filter(
        is_valid=True, inference_event__recorded_at__gte=lo, inference_event__recorded_at__lt=hi
    ).count()
    days = (end - start).days + 1
    bad_rows = int((inspection_df["ok_count"] + inspection_df["ng_count"]
                    + inspection_df["unknown_count"] != inspection_df["total_count"]).sum())
    success_without_event = InspectionJob.objects.filter(status="SUCCESS", inferenceevent__isnull=True).count()
    event_with_bad_job = InferenceEvent.objects.filter(~Q(job__status="SUCCESS")).count()
    file_total = int(pd.read_parquet(inspection_file)["total_count"].sum())
    file_detect = int(pd.read_parquet(defect_file)["detect_count"].sum()) if len(defect_df) else 0

    checks = [
        _check("V1", "운영 DB 결과 건수 = Mart total_count 합계",
               source_count, int(inspection_df["total_count"].sum())),
        _check("V2", "운영 DB 결과 건수 = Silver 건수", None, None,
               skip_reason="Bronze·Silver 계층 보류"),
        _check("V3", "운영 DB 기준 통과 검출 수 = Mart detect_count 합계",
               valid_count, int(defect_df["detect_count"].sum()) if len(defect_df) else 0),
        _check("V4", "모든 행에서 ok + ng + unknown = total (틀린 행 수)", 0, bad_rows),
        _check("V5", "날짜 행 수 = 기간 일수 (빈 날 0으로 채움)", days, len(inspection_df)),
        _check("V6", "SUCCESS인데 결과 없는 Job + SUCCESS 아닌데 결과 있는 Job", 0,
               success_without_event + event_with_bad_job),
        _check("V7", "저장한 Parquet를 다시 읽은 합계 = 집계 합계",
               [int(inspection_df["total_count"].sum()), valid_count], [file_total, file_detect]),
    ]
    passed = all(c["result"] != "FAIL" for c in checks)
    return source_count, checks, passed


# =============================================================================
# 3. 실행: 집계 → 파일 저장 → 검증 → MartSnapshot 1줄
# =============================================================================
def build_mart(start, end, root=MART_ROOT):
    generated_at = timezone.now()
    run_dir = Path(root) / timezone.localtime(generated_at).strftime("%Y%m%d_%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)

    inspection_df = pd.DataFrame(inspection_summary(start, end), columns=INSPECTION_COLUMNS)
    defect_df = pd.DataFrame(defect_summary(start, end), columns=DEFECT_COLUMNS)

    files = {}
    for name, df in [("daily_inspection_summary", inspection_df), ("daily_defect_summary", defect_df)]:
        parquet_path = run_dir / f"{name}.parquet"
        df.to_parquet(parquet_path, index=False)                                   # 분석용
        df.to_json(run_dir / f"{name}.json", orient="records", force_ascii=False, indent=2)  # 사람이 보는 용
        files[name] = parquet_path

    source_count, checks, passed = verify(
        start, end, inspection_df, defect_df,
        files["daily_inspection_summary"], files["daily_defect_summary"],
    )

    try:
        output_dir = str(run_dir.relative_to(settings.BASE_DIR))
    except ValueError:
        output_dir = str(run_dir)

    summary = {
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "source": "operational_db",   # Silver가 생기면 "silver"
        "marts": {
            "daily_inspection_summary": {
                "rows": len(inspection_df),
                "total_count": int(inspection_df["total_count"].sum()),
            },
            "daily_defect_summary": {
                "rows": len(defect_df),
                "detect_count": int(defect_df["detect_count"].sum()) if len(defect_df) else 0,
            },
        },
        "checks": checks,
        "passed": passed,
    }
    snapshot = MartSnapshot.objects.create(
        generated_at=generated_at,
        source_count=source_count,
        output_dir=output_dir,
        summary=summary,
    )
    return snapshot
