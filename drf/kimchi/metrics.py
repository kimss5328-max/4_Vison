"""파이프라인 Prometheus 지표 (12/21, 12-5 STEP 2·3, 모니터링 약속 초안 5절)

- django 프로세스: views.inspect가 INSPECT를 센다 → django:8000/metrics (metrics_view)
- worker 프로세스: tasks.run_inspection이 FINISHED·STAGE를 기록한다
  → config/celery.py가 여러 프로세스 값을 합쳐 worker:9101/metrics로 보여 준다
- 로그는 ms, 지표는 초 (ms / 1000)
- 측정 코드가 검사 기능을 망치면 안 된다 → 기록은 모두 safe_record로 감싼다
"""

import logging

from django.http import HttpResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

logger = logging.getLogger(__name__)

# 약속 3절: 수업과 같은 구간(초). ai_service/metrics.py와 같다
BUCKETS = (.005, .01, .05, .1, .25, .5, 1, 2, 5, 10, 30, 60, 120, 300, 600)

# M01·M02 검사 접수 결과 — 라이브러리가 끝에 _total을 붙인다 → kimchi_inspect_requests_total
# 409 duplicate는 세지 않는다 (12/21 결정 1)
INSPECT = Counter(
    "kimchi_inspect_requests",
    "Inspect requests by result",
    ["result"],
)

# M03 작업 완료 (성공/실패). 실패 원인(error_code)은 라벨로 붙이지 않는다 (12/21 결정 5)
FINISHED = Counter(
    "kimchi_jobs_finished",
    "Finished inspection jobs by outcome",
    ["outcome"],
)

# M05·M06·M08·M09 구간 시간
#   stage: queue_wait / ai_http / inference / save / total
#   outcome: success / failure — 실패도 total에 넣고 따로 볼 수 있게 (12/21 결정 2)
#   queue_wait·total은 성공·실패 둘 다, ai_http·inference·save는 성공만 기록
STAGE = Histogram(
    "kimchi_stage_duration_seconds",
    "Pipeline stage duration",
    ["stage", "outcome"],
    buckets=BUCKETS,
)

# 한 번도 안 생긴 값도 0으로 보이게 미리 만든다 (Grafana에서 'No data' 대신 0)
for _result in ("accepted", "cached", "queue_unavailable"):
    INSPECT.labels(_result)
for _outcome in ("success", "failure"):
    FINISHED.labels(_outcome)
    STAGE.labels("queue_wait", _outcome)   # 큐 대기는 성공·실패 모두 (작업이 끝날 때 기록)
    STAGE.labels("total", _outcome)
for _stage in ("ai_http", "inference", "save"):
    STAGE.labels(_stage, "success")        # AI·저장 시간은 성공한 작업만 (12/21 결정 4)


def safe_record(record, *args):
    """측정 기록이 실패해도 오류를 밖으로 내보내지 않는다 (검사 작업이 FAILED가 되지 않게)"""
    try:
        record(*args)
    except Exception:
        logger.warning("metrics 기록 실패: %s", getattr(record, "__name__", record), exc_info=True)


def count(counter, label):
    """Counter 1 더하기 (라벨 1개)"""
    safe_record(lambda: counter.labels(label).inc())


def observe_ms(stage, ms, outcome="success"):
    """구간 시간(ms)을 초로 바꿔 기록한다. None·음수는 기록하지 않는다 (12/21 결정 3·4)"""
    if ms is None:
        return
    try:
        seconds = float(ms) / 1000
    except (TypeError, ValueError):
        return
    if seconds < 0:   # VM 시계 점프로 생긴 음수 (12/18). 로그에는 원래 값이 남아 있다
        return
    safe_record(lambda: STAGE.labels(stage, outcome).observe(seconds))


def metrics_view(request):
    """GET /metrics — Prometheus(job="django")가 5초마다 가져간다. DRF가 아닌 일반 Django 함수"""
    return HttpResponse(generate_latest(), content_type=CONTENT_TYPE_LATEST)