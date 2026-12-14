"""
Mart 집계 (05 문서 5-4·5-5·5-6, 작업표 16·17번)

lake/silver/<날짜>/  ──집계──▶  Mart 2종  ──저장──▶  lake/mart/<실행시각>/
                                  ├ daily_inspection_summary  (날짜 1행)
                                  └ daily_defect_summary      (날짜 + 클래스 1행)

- build_mart는 Silver Parquet를 읽어 집계한다 (silver_inspection_summary, silver_defect_summary).
  실행 순서: build_bronze → build_silver → build_mart
- 화면 통계 dashboard_stats(views.py)는 운영 DB를 바로 읽는다 (inspection_summary, defect_summary).
  방금 검사한 결과가 바로 보여야 하기 때문이다 (12/10 결정).
- 두 경로의 숫자가 같은지는 검증 V8·V9가 확인한다 → 화면 숫자 = Mart 숫자
- 날짜는 recorded_at을 한국시간(Asia/Seoul)으로 바꾼 날짜다.
"""

import json
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pyarrow.parquet as pq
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
# 1. 집계 — 운영 DB에서 (화면 통계 dashboard_stats가 쓴다. Mart 검증 V8·V9의 기준값이기도 하다)
#    05 문서 5-6 Lakehouse → Mart 매핑
# =============================================================================
#날짜 시각 범위 (시작일, 끝나는 일)
def kst_range(start, end):
    """KST 날짜 start ~ end를 시각 범위 [start 00:00, end+1 00:00)로"""
    return (
        datetime.combine(start, time.min, tzinfo=KST),
        datetime.combine(end + timedelta(days=1), time.min, tzinfo=KST),
    )


#날짜별 통계
#InferenceEvent = models.py
def inspection_summary(start, end):
    """daily_inspection_summary: 날짜(KST)별 OK·NG·UNKNOWN 수, 전체 수, 평균 추론 시간"""
    lo, hi = kst_range(start, end)
    events = (
        InferenceEvent.objects.filter(recorded_at__gte=lo, recorded_at__lt=hi)
        .annotate(day=TruncDate("recorded_at", tzinfo=KST))
    )

    # 날짜별로 한 번에 센다: 판정별 건수(FILTER) + 평균 추론 시간
    by_day = {
        row["day"]: row
        for row in events.values("day").annotate(
            ok=Count("id", filter=Q(decision="OK")),
            ng=Count("id", filter=Q(decision="NG")),
            unknown=Count("id", filter=Q(decision="UNKNOWN")),
            avg=Avg(Cast(KeyTextTransform("inference", "job__durations_ms"), FloatField())),
        )
    }

    rows = []
    day = start
    while day <= end:  # 데이터가 없는 날은 0으로 채운다
        c = by_day.get(day, {})
        ok, ng, unknown = c.get("ok", 0), c.get("ng", 0), c.get("unknown", 0)
        avg = c.get("avg")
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

#DetectionResult = models.py에서 가져옴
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
# 1-2. 집계 — Silver에서 (build_mart가 쓴다)
# =============================================================================
def _days(start, end):
    day = start
    while day <= end:
        yield day
        day += timedelta(days=1)

#파일을 읽어 행을 모으기만 함
def read_silver(start, end, root=None):
    """기간 안 날짜별 Silver를 읽는다. (결과 행들, 검출 행들, Silver가 없는 날짜들)

    Silver가 없거나 검증에 실패한 날은 건너뛴다. 그날은 Mart에 0으로 들어가고,
    없는 날짜 목록은 실행 기록(summary.missing_silver_days)에 남는다 (12/10 결정).
    """
    #MANIFEST_NAME = bronze.py에서 가져옴
    from .silver import MANIFEST_NAME, SILVER_ROOT      # silver.py가 이 파일의 KST를 쓰므로 여기서 불러온다

    root = Path(root) if root is not None else SILVER_ROOT
    events, detections, missing = [], [], []
    for day in _days(start, end):
        day_dir = root / day.strftime("%Y%m%d")
        manifest_path = day_dir / MANIFEST_NAME
        passed = False
        if manifest_path.exists():
            with manifest_path.open(encoding="utf-8") as f:
                passed = bool(json.load(f).get("passed"))
        if not passed:
            missing.append(day.isoformat())
            continue
        events += pq.read_table(day_dir / "silver_inspection_events.parquet").to_pylist()
        detections += pq.read_table(day_dir / "silver_detections.parquet").to_pylist()
    return events, detections, missing

#추론 시간 평균 구하기
def silver_inspection_summary(start, end, events):
    """daily_inspection_summary: inspection_summary와 같은 모양. Silver의 date_kst로 센다"""
    counts, times = {}, {}
    for e in events:
        day = e["date_kst"]
        counts.setdefault(day, {}).setdefault(e["decision"], 0)
        counts[day][e["decision"]] += 1
        if e["inference_ms"] is not None:
            times.setdefault(day, []).append(e["inference_ms"])

    rows = []
    for day in _days(start, end):  # Silver가 없는 날, 검사가 없는 날은 0으로 채운다
        c = counts.get(day, {})
        ok, ng, unknown = c.get("OK", 0), c.get("NG", 0), c.get("UNKNOWN", 0)
        t = times.get(day)
        rows.append({
            "date": day.isoformat(),
            "ok_count": ok,
            "ng_count": ng,
            "unknown_count": unknown,
            "total_count": ok + ng + unknown,
            "avg_inference_ms": round(sum(t) / len(t), 1) if t else None,
        })
    return rows

#각 이물 검출 통계
def silver_defect_summary(detections):
    """daily_defect_summary: defect_summary와 같은 모양. is_valid=True만 센다"""
    counts = {}
    for d in detections:
        if d["is_valid"]:
            key = (d["date_kst"], d["class_id"], d["label"])
            counts[key] = counts.get(key, 0) + 1
    return [
        {"date": day.isoformat(), "class_id": class_id, "label": label, "detect_count": n}
        for (day, class_id, label), n in sorted(counts.items())
    ]


# =============================================================================
# 2. 검증 (Step 7 검증 항목 V1~V9)
# =============================================================================
def _check(check_id, name, expected, actual, skip_reason=None):
    if skip_reason:
        return {"id": check_id, "name": name, "result": "SKIP", "reason": skip_reason}
    return {"id": check_id, "name": name, "expected": expected, "actual": actual,
            "result": "PASS" if expected == actual else "FAIL"}

#날짜별 통계 확인 코드
def _count_differences(db_inspection, db_defect, inspection_df, defect_df):
    """화면 통계(운영 DB)와 Mart(Silver)의 건수가 다른 행 수"""
    keys = ["date", "ok_count", "ng_count", "unknown_count", "total_count"]
    from_db = {tuple(r[k] for k in keys) for r in db_inspection}
    from_silver = {tuple(r[k] for k in keys) for r in inspection_df[keys].to_dict("records")}
    defect_db = {(r["date"], r["class_id"], r["label"], r["detect_count"]) for r in db_defect}
    defect_silver = {(r["date"], int(r["class_id"]), r["label"], int(r["detect_count"]))
                     for r in defect_df.to_dict("records")}
    return len(from_db ^ from_silver) // 2 + len(defect_db ^ defect_silver)

#날짜별 평균
def _avg_differences(db_inspection, inspection_df):
    """평균 추론 시간이 0.1ms 넘게 다른 날짜 수 (한쪽만 비어 있어도 다른 것으로 센다)"""
    from_db = {r["date"]: r["avg_inference_ms"] for r in db_inspection}
    different = 0
    for r in inspection_df.to_dict("records"):
        a, b = from_db.get(r["date"]), r["avg_inference_ms"]
        b = None if b is None or pd.isna(b) else float(b)
        if (a is None) != (b is None) or (a is not None and abs(a - b) > 0.1):
            different += 1
    return different

#
def verify(start, end, inspection_df, defect_df, inspection_file, defect_file, silver_rows):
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
    # 운영 DB 집계는 한 번만 구해서 V8·V9가 같이 쓴다 (화면 통계와 같은 함수)      
    db_inspection = inspection_summary(start, end)                                 
    db_defect = defect_summary(start, end)                                          

    checks = [
        _check("V1", "운영 DB 결과 건수 = Mart total_count 합계",
               source_count, int(inspection_df["total_count"].sum())),
        _check("V2", "운영 DB 결과 건수 = Silver 건수", source_count, silver_rows),
        _check("V3", "운영 DB 기준 통과 검출 수 = Mart detect_count 합계",
               valid_count, int(defect_df["detect_count"].sum()) if len(defect_df) else 0),
        _check("V4", "모든 행에서 ok + ng + unknown = total (틀린 행 수)", 0, bad_rows),
        _check("V5", "날짜 행 수 = 기간 일수 (빈 날 0으로 채움)", days, len(inspection_df)),
        _check("V6", "SUCCESS인데 결과 없는 Job + SUCCESS 아닌데 결과 있는 Job", 0,
               success_without_event + event_with_bad_job),
                _check("V7", "저장한 Parquet를 다시 읽은 합계 = 집계 합계",
               [int(inspection_df["total_count"].sum()),
                int(defect_df["detect_count"].sum()) if len(defect_df) else 0],
               [file_total, file_detect]),
        _check("V8", "운영 DB로 센 값 = Silver로 센 값 (날짜별 판정 수, 클래스별 검출 수가 다른 행 수)",
               0, _count_differences(db_inspection, db_defect, inspection_df, defect_df)),   
        _check("V9", "운영 DB 평균 추론 시간 = Silver 평균 추론 시간 (0.1ms 넘게 다른 날짜 수)",
               0, _avg_differences(db_inspection, inspection_df)),                            
    ]
    passed = all(c["result"] != "FAIL" for c in checks)
    return source_count, checks, passed


# =============================================================================
# 3. 실행: 집계 → 파일 저장 → 검증 → MartSnapshot 1줄
# =============================================================================
def build_mart(start, end, root=MART_ROOT, silver_root=None):
    generated_at = timezone.now()
    run_dir = Path(root) / timezone.localtime(generated_at).strftime("%Y%m%d_%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)

    events, detections, missing_days = read_silver(start, end, silver_root)
    inspection_df = pd.DataFrame(silver_inspection_summary(start, end, events), columns=INSPECTION_COLUMNS)
    defect_df = pd.DataFrame(silver_defect_summary(detections), columns=DEFECT_COLUMNS)

    files = {}
    for name, df in [("daily_inspection_summary", inspection_df), ("daily_defect_summary", defect_df)]:
        parquet_path = run_dir / f"{name}.parquet"
        df.to_parquet(parquet_path, index=False)                                   # 분석용
        df.to_json(run_dir / f"{name}.json", orient="records", force_ascii=False, indent=2)  # 사람이 보는 용
        files[name] = parquet_path

    source_count, checks, passed = verify(
        start, end, inspection_df, defect_df,
        files["daily_inspection_summary"], files["daily_defect_summary"], len(events),
    )

    try:
        output_dir = str(run_dir.relative_to(settings.BASE_DIR))
    except ValueError:
        output_dir = str(run_dir)

    summary = {
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "source": "silver",
        "missing_silver_days": missing_days,     # Silver가 없어서 0으로 채운 날짜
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