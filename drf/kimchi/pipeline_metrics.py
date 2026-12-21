"""Redis 큐 길이·DB 대기 작업 수 (12/21, 12-5 STEP 4, 모니터링 약속 초안 5절 M04)

Prometheus(job="pipeline")가 django:8000/pipeline-metrics로 10초마다 가져간다.
부를 때마다 그 순간의 값을 세서 돌려준다 (미리 쌓아 두지 않음).
worker는 프로세스가 여러 개라 Gauge를 쓰지 않고 여기서 센다 (약속 4절).
"""

import logging

from django.conf import settings
from django.db.models import Count
from django.http import HttpResponse
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Gauge, generate_latest
from redis import Redis

from .models import InspectionJob

logger = logging.getLogger(__name__)

REDIS_TIMEOUT_SEC = 2   # Prometheus 수집 제한시간(8초)보다 짧게 — Redis가 꺼지면 빨리 503


def pipeline_metrics(request):
    """GET /pipeline-metrics — Redis 큐 길이와 PENDING·RUNNING 작업 수"""
    # 요청마다 새 registry: 기본 registry에 만들면 두 번째 요청부터 중복 등록 오류가 난다
    registry = CollectorRegistry()
    depth = Gauge(
        "kimchi_redis_queue_depth",
        "Ready messages in the Celery queue",
        registry=registry,
    )
    in_progress = Gauge(
        "kimchi_jobs_in_progress",
        "Inspection jobs not finished yet",
        ["status"],
        registry=registry,
    )

    # 큐 이름은 settings에서 읽고, 없으면 Celery 기본값 "celery" (12/21 결정 9)
    queue_name = getattr(settings, "CELERY_TASK_DEFAULT_QUEUE", "celery")
    try:
        with Redis.from_url(
            settings.CELERY_BROKER_URL,
            socket_connect_timeout=REDIS_TIMEOUT_SEC,
            socket_timeout=REDIS_TIMEOUT_SEC,
        ) as client:
            queue_length = client.llen(queue_name)
    except Exception:
        # Redis 접속·조회 실패 → 503, Targets에서 pipeline이 DOWN으로 보인다 (12/21 결정 6)
        logger.warning("pipeline_metrics: Redis 큐 조회 실패 queue=%s", queue_name, exc_info=True)
        return HttpResponse("Redis queue query failed\n", status=503, content_type="text/plain")
    depth.set(queue_length)

    # DB 대기 작업 수. 기간 조건 없음 — 오래된 것은 Django 시작 때 fail_stale()이 정리 (12/21 결정 7)
    counts = {"PENDING": 0, "RUNNING": 0}   # 0인 상태도 줄이 끊기지 않게 항상 채운다
    rows = (
        InspectionJob.objects.filter(status__in=counts.keys())
        .values("status")
        .annotate(n=Count("pk"))
    )
    for row in rows:
        counts[row["status"]] = row["n"]
    for job_status, n in counts.items():
        in_progress.labels(job_status).set(n)

    return HttpResponse(generate_latest(registry), content_type=CONTENT_TYPE_LATEST)