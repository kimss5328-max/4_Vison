"""
Lakehouse 자동 갱신 (12/31 16-4 "검사 데이터와 품질 대시보드 연동")

카메라로 한 장 찍으면 → 검사 결과가 DB에 저장되고 → 이 작업이 주기적으로(Celery Beat)
Bronze(JSONL) → Silver(Parquet) → Gold(Mart) 를 다시 만든다 → 관리자 대시보드가 Gold를 읽는다.

- 기간: 대시보드가 부르는 기간과 같은 "오늘까지 30일" (dashboard.js loadStats)
- 오늘: 검사가 계속 들어오므로 Bronze·Silver를 매번 다시 만든다 (overwrite)
- 지난날: 없을 때만 만든다 (Bronze는 만든 뒤 고치지 않는다 — bronze.py 원칙)
- 새 검사 결과가 없으면 건너뛴다 → 1분마다 돌아도 Mart 폴더·MartSnapshot이 쌓이지 않는다
- Bronze·Silver·Mart 함수는 그대로 쓴다 (김성섭·김도은 코드, 계산을 바꾸지 않음)
"""
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from . import bronze, mart, silver
from .models import InferenceEvent, MartSnapshot

PERIOD_DAYS = 30   # dashboard.js loadStats: start = end - 29


def gold_period(today=None):
    """Gold가 다루는 기간 (start, end) — 오늘까지 30일"""
    end = today or timezone.localdate()
    return end - timedelta(days=PERIOD_DAYS - 1), end


def _period_dict(start, end):
    return {"start": start.isoformat(), "end": end.isoformat()}


def latest_snapshot(start, end):
    """기간이 같은 가장 최근 MartSnapshot (없으면 None)"""
    for snap in MartSnapshot.objects.order_by("-generated_at", "-id")[:20]:
        if snap.summary.get("period") == _period_dict(start, end):
            return snap
    return None


def refresh_lakehouse(today=None, bronze_root=None, silver_root=None, mart_root=None):
    """Bronze → Silver → Gold를 오늘 기준으로 다시 만든다. 결과 요약(dict)을 돌려준다"""
    bronze_root = Path(bronze_root or bronze.BRONZE_ROOT)
    silver_root = Path(silver_root or silver.SILVER_ROOT)
    mart_root = Path(mart_root or mart.MART_ROOT)
    start, end = gold_period(today)

    # 새 결과가 없으면 건너뛴다 (마지막 Gold와 DB 결과 건수가 같으면).
    # 검증이 FAIL이었어도 같은 데이터로 다시 만들면 또 FAIL이라 1분마다 쌓이지 않게 건너뛴다.
    # 그때 대시보드는 운영 DB로 보여 준다 (views.dashboard_stats)
    lo, hi = mart.kst_range(start, end)
    db_count = InferenceEvent.objects.filter(recorded_at__gte=lo, recorded_at__lt=hi).count()
    last = latest_snapshot(start, end)
    if last and last.source_count == db_count:
        return {"skipped": True, "db_count": db_count, "snapshot_id": last.id,
                "passed": bool(last.summary.get("passed"))}

    # 지난날: Bronze·Silver가 없을 때만 만든다
    day = start
    while day < end:
        try:
            bronze.build_bronze(day, root=bronze_root)
        except bronze.BronzeExists:
            pass
        try:
            silver.build_silver(day, bronze_root=bronze_root, root=silver_root)
        except silver.SilverExists:
            pass
        day += timedelta(days=1)

    # 오늘: 매번 다시 만든다
    bronze_manifest = bronze.build_bronze(end, root=bronze_root, overwrite=True)
    silver_manifest = silver.build_silver(end, bronze_root=bronze_root, root=silver_root, overwrite=True)
    snapshot = mart.build_mart(start, end, root=mart_root, silver_root=silver_root)

    return {
        "skipped": False,
        "db_count": db_count,
        "snapshot_id": snapshot.id,
        "passed": bool(snapshot.summary.get("passed")),
        "today_bronze_rows": bronze_manifest["files"]["bronze_events"]["rows"],
        "today_silver_rows": silver_manifest["files"]["silver_inspection_events"]["rows"],
        "gold_total": snapshot.summary["marts"]["daily_inspection_summary"]["total_count"],
        "output_dir": snapshot.output_dir,
    }


def read_gold(snapshot):
    """MartSnapshot의 Gold 파일(JSON)을 읽는다 → (daily, defects). 파일이 없으면 None"""
    import json
    run_dir = Path(snapshot.output_dir)
    if not run_dir.is_absolute():
        run_dir = Path(settings.BASE_DIR) / run_dir
    try:
        with (run_dir / "daily_inspection_summary.json").open(encoding="utf-8") as f:
            daily = json.load(f)
        with (run_dir / "daily_defect_summary.json").open(encoding="utf-8") as f:
            defects = json.load(f)
    except (OSError, ValueError):
        return None
    return daily, defects
