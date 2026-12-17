"""
Celery 작업 — 검사 1건 처리 (12/16 10회차 비동기)

흐름 (파이프라인 ⑤~⑧):
    Redis에서 job_id를 꺼냄 → Job을 RUNNING으로 → AI 서버 호출
    → InferenceEvent + DetectionResult 저장 → Job을 SUCCESS (실패하면 FAILED)

- job_id 하나만 받는다. 나머지는 DB에서 읽는다.
- 판정 규칙은 inspection.py에 있다 (뷰와 같은 함수를 쓴다).
- 로그에는 job_id와 Celery task_id를 함께 남긴다 (12/16 결정, 추적용).
- 재시도는 넣지 않았다. 비동기가 정상 동작한 뒤에 정한다 (12/16 결정).
"""

import logging
import uuid
from time import perf_counter

from celery import shared_task
from django.conf import settings
from django.db import transaction

from ai_gateway.services import request_predict

from .inspection import decide, elapsed_ms, mark_failed, parse_detections, read_image_for_ai
from .models import AIModel, DetectionResult, InferenceEvent, InspectionJob

logger = logging.getLogger("kimchi.tasks")


@shared_task(bind=True, name="kimchi.run_inspection")
def run_inspection(self, job_id):
    """검사 요청 1건을 처리한다. 돌려주는 값은 쓰지 않는다 (상태는 DB에서 조회)"""
    task_id = self.request.id
    tag = f"job_id={job_id} task_id={task_id}"
    started = perf_counter()

    # PENDING일 때만 가져간다. 같은 job이 두 번 들어와도 한 번만 처리된다.
    claimed = InspectionJob.objects.filter(pk=job_id, status="PENDING").update(status="RUNNING")
    if not claimed:
        job = InspectionJob.objects.filter(pk=job_id).first()
        logger.warning("%s 건너뜀 (status=%s)", tag, job.status if job else "없음")
        return

    job = InspectionJob.objects.select_related("image").get(pk=job_id)
    logger.info("%s 검사 시작 image_id=%s", tag, job.image_id)

    ai_http_ms = None
    try:
        upload = read_image_for_ai(job.image)

        ai_started = perf_counter()
        result = request_predict(upload, job_id=job.id)   # 실패하면 ApiError / (12/16) X-Job-Id 헤더로 AI 서버 로그와 연결
        ai_http_ms = elapsed_ms(ai_started)

        ai_model = AIModel.objects.filter(model_key=result.get("model_key")).first()
        if ai_model is None:
            raise ValueError(f"등록되지 않은 model_key: {result.get('model_key')}")

        threshold = settings.INSPECT_THRESHOLD    # 저장은 기본값만 (12/9 결정)
        detections = parse_detections(
            result.get("detections"), threshold, settings.INSPECT_THRESHOLD_BY_CLASS
        )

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
                "ai_http": ai_http_ms,
                "inference": result.get("inference_ms"),
                "total": elapsed_ms(started),
            }
            job.save(update_fields=["status", "durations_ms"])

        logger.info("%s 검사 완료 decision=%s 검출=%s건", tag, event.decision, len(detections))

    except Exception as e:
        # 어떤 이유로 끝나든 RUNNING으로 남기지 않는다
        durations = {"total": elapsed_ms(started)}
        if ai_http_ms is not None:
            durations["ai_http"] = ai_http_ms
        mark_failed(job, durations)
        logger.exception("%s 검사 실패: %s", tag, e)