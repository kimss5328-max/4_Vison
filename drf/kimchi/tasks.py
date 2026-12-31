"""
Celery 작업 — 검사 1건 처리 (12/16 10회차 비동기)

흐름 (파이프라인 ⑤~⑧):
    Redis에서 job_id를 꺼냄 → Job을 RUNNING으로 → AI 서버 호출
    → InferenceEvent + DetectionResult 저장 → Job을 SUCCESS (실패하면 FAILED)

- job_id 하나만 받는다. 나머지는 DB에서 읽는다.
- 판정 규칙은 inspection.py에 있다 (뷰와 같은 함수를 쓴다).
- 로그에는 job_id를 모든 줄에, Celery task_id는 task_start에 남긴다 (12/16 결정, 추적용 → 로그 구조 적용).
- 재시도는 넣지 않았다. 비동기가 정상 동작한 뒤에 정한다 (12/16 결정).
"""

import logging
import uuid
from time import perf_counter

from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from ai_gateway.services import request_predict

from .inspection import decide, elapsed_ms, mark_failed, parse_detections, read_image_for_ai
from .logs import error_code_of, log_event   # 파이프라인 로그 (12/16)
from .metrics import FINISHED, count, observe_ms   # Prometheus 지표 (12/21)
from .models import AIModel, DetectionResult, InferenceEvent, InspectionJob

logger = logging.getLogger("kimchi.tasks")


@shared_task(bind=True, name="kimchi.run_inspection")
def run_inspection(self, job_id):
    """검사 요청 1건을 처리한다. 돌려주는 값은 쓰지 않는다 (상태는 DB에서 조회)

    로그(12/16 로그 구조 적용): task_start → ai_done → task_success / 실패 task_failed / 중복 task_skipped
    실패 구간(stage): image(이미지 읽기) / ai(AI 호출·응답 확인) / save(판정·저장)
    """
    started = perf_counter()
    worker = self.request.hostname   # (12/16) 어느 워커가 처리했는지

    # PENDING일 때만 가져간다. 같은 job이 두 번 들어와도 한 번만 처리된다.
    claimed = InspectionJob.objects.filter(pk=job_id, status="PENDING").update(status="RUNNING")
    if not claimed:
        job = InspectionJob.objects.filter(pk=job_id).first()
        log_event("worker", "task_skipped", job_id, level=logging.WARNING,
                  status=job.status if job else "NOT_FOUND", worker=worker)   # (12/16)
        return

    job = InspectionJob.objects.select_related("image").get(pk=job_id)
    queue_wait_ms = round((timezone.now() - job.created_at).total_seconds() * 1000, 1)   # (12/16) 접수 → 워커 시작
    log_event("worker", "task_start", job_id, status="RUNNING", queue_wait_ms=queue_wait_ms,
              worker=worker, task_id=self.request.id, image_id=job.image_id)   # (12/16)

    stage = "image"
    ai_http_ms = None
    try:
        prep_started = perf_counter()
        upload = read_image_for_ai(job.image)
        prep_ms = elapsed_ms(prep_started)

        stage = "ai"
        ai_started = perf_counter()
        result = request_predict(upload, job_id=job.id)   # 실패하면 ApiError / (12/16) X-Job-Id 헤더로 AI 서버 로그와 연결
        ai_http_ms = elapsed_ms(ai_started)
        log_event("worker", "ai_done", job_id, status="RUNNING", prep_ms=prep_ms,
                  ai_http_ms=ai_http_ms, inference_ms=result.get("inference_ms"))   # (12/16)

        ai_model = AIModel.objects.filter(model_key=result.get("model_key")).first()
        if ai_model is None:
            raise ValueError(f"등록되지 않은 model_key: {result.get('model_key')}")

        stage = "save"
        threshold = settings.INSPECT_THRESHOLD    # 저장은 기본값만 (12/9 결정)
        detections = parse_detections(
            result.get("detections"), threshold, settings.INSPECT_THRESHOLD_BY_CLASS
        )

        save_started = perf_counter()   # (12/16) 검사 결과 저장시간 = atomic 블록 앞뒤만
        with transaction.atomic():
            event = InferenceEvent.objects.create(
                event_id=f"evt-{uuid.uuid4()}",
                job=job,
                ai_model=ai_model,
                decision=decide(detections),
                threshold=threshold,
            )
            DetectionResult.objects.bulk_create(
                DetectionResult(inference_event=event, **d) for d in detections
            )
            job.status = "SUCCESS"
            job.durations_ms = {
                "queue_wait": queue_wait_ms,                 # (12/16)
                "ai_http": ai_http_ms,
                "inference": result.get("inference_ms"),
                "save": elapsed_ms(save_started),            # (12/16) Job 저장 직전까지 (자기 자신은 못 넣음)
                "total": elapsed_ms(started),
            }
            job.save(update_fields=["status", "durations_ms"])
        save_ms = elapsed_ms(save_started)

        total_ms = elapsed_ms(started)
        log_event("worker", "task_success", job_id, status="SUCCESS", save_ms=save_ms,
                  total_ms=total_ms, decision=event.decision,
                  detections=len(detections))   # (12/16)
        # (12/21) 성공한 작업만 구간 시간 기록. 측정이 실패해도 오류를 내지 않는다(safe_record)
        observe_ms("queue_wait", queue_wait_ms)                 # M05 큐 대기 (음수면 기록 안 함)
        observe_ms("ai_http", ai_http_ms)                       # M06 AI 왕복
        observe_ms("inference", result.get("inference_ms"))     # M06 추론 (FastAPI가 준 값)
        observe_ms("save", save_ms)                             # M08 저장
        observe_ms("total", total_ms)                           # M09 전체 (outcome=success)
        count(FINISHED, "success")                              # M03 완료

    except Exception as e:
        # 어떤 이유로 끝나든 RUNNING으로 남기지 않는다
        durations = {"queue_wait": queue_wait_ms, "total": elapsed_ms(started)}
        if ai_http_ms is not None:
            durations["ai_http"] = ai_http_ms
        mark_failed(job, durations)
        code = error_code_of(e)
        log_event("worker", "task_failed", job_id, level=logging.ERROR, status="FAILED",
                  error_code=code, stage=stage, total_ms=durations["total"])   # (12/16)
        observe_ms("queue_wait", queue_wait_ms, outcome="failure")   # (12/21) M05 실패한 작업의 큐 대기
        observe_ms("total", durations["total"], outcome="failure")   # (12/21) M09 실패도 total에, 라벨로 분리
        count(FINISHED, "failure")                                   # (12/21) M03 실패
        if code == "UNKNOWN":
            # 오류 코드가 없는 예상 밖 오류만 원인 추적용 traceback을 남긴다 (12/16)
            logger.exception("job_id=%s 예상하지 못한 오류 stage=%s", job_id, stage)

# =============================================================================
# (12/31) 16-4 Lakehouse 자동 갱신 — Celery Beat가 주기적으로 부른다 (settings.CELERY_BEAT_SCHEDULE)
#   DB → Bronze(JSONL) → Silver(Parquet) → Gold(Mart). 새 결과가 없으면 건너뛴다 (lakehouse.py)
#   검사가 아니라서 job_id는 "-"로 남긴다. 실패해도 검사(run_inspection)에는 영향이 없다.
# =============================================================================
@shared_task(name="kimchi.refresh_lakehouse")
def refresh_lakehouse_task():
    from .lakehouse import refresh_lakehouse   # (12/31) 검사 작업을 불러올 때 pandas를 먼저 읽지 않게
    started = perf_counter()
    try:
        result = refresh_lakehouse()
    except Exception as e:
        log_event("worker", "lakehouse_failed", "-", level=logging.ERROR,
                  error=str(e)[:200], total_ms=elapsed_ms(started))   # (12/31)
        logger.exception("Lakehouse 갱신 실패")
        return
    event = "lakehouse_skipped" if result["skipped"] else "lakehouse_refreshed"
    log_event("worker", event, "-", total_ms=elapsed_ms(started), **{k: v for k, v in result.items() if k != "skipped"})   # (12/31)
