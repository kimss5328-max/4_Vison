"""
Celery 앱 설정 (12/16 10회차 비동기 검사)

브로커는 Redis. 결과 저장소(result backend)는 쓰지 않는다.
검사 상태와 결과는 PostgreSQL의 InspectionJob·InferenceEvent에서 읽는다 (12/16 결정).
worker 실행: celery -A config worker -l info
"""
import logging
import os

from celery import Celery
from celery.signals import worker_ready   # (12/21) worker 지표 9101

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("kimchi")

# settings.py의 CELERY_로 시작하는 설정을 가져온다 (CELERY_BROKER_URL → broker_url)
app.config_from_object("django.conf:settings", namespace="CELERY")

# 각 앱의 tasks.py를 찾는다 (kimchi/tasks.py)
app.autodiscover_tasks()



# =============================================================================
# (12/21) worker 지표 창구 — 12-5 STEP 3, 모니터링 약속 초안 7절
# worker는 프로세스가 여러 개(동시 처리 2)라 프로세스마다 센 값을 파일로 남긴다.
# 폴더는 compose의 PROMETHEUS_MULTIPROC_DIR (tmpfs, 켤 때마다 비워짐 — 성섭).
# worker가 준비되면 그 파일들을 합쳐 9101 포트로 보여 준다 → Prometheus job="worker"
# =============================================================================
WORKER_METRICS_PORT = 9101
_metrics_logger = logging.getLogger("kimchi.metrics")


@worker_ready.connect
def expose_worker_metrics(**kwargs):
    """worker가 준비되면 9101 창구를 연다. 실패해도 worker는 검사를 계속한다 (12/21 결정 8)"""
    if not os.environ.get("PROMETHEUS_MULTIPROC_DIR"):
        _metrics_logger.warning("PROMETHEUS_MULTIPROC_DIR가 없어 worker 지표 창구(9101)를 열지 않습니다")
        return
    try:
        from prometheus_client import CollectorRegistry, multiprocess, start_http_server

        registry = CollectorRegistry()
        multiprocess.MultiProcessCollector(registry)   # 여러 worker 프로세스의 값을 합친다
        start_http_server(WORKER_METRICS_PORT, registry=registry)
        _metrics_logger.info("worker 지표 창구 열림 port=%s", WORKER_METRICS_PORT)
    except Exception:
        _metrics_logger.exception("worker 지표 창구(9101)를 열지 못했습니다. 검사는 계속합니다")