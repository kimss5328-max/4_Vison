# 07_DB설계기준선 7-1 샘플 데이터 입력 (Job 5건, Event 4건, Detection 5건)
#
#   python manage.py shell < sample_7_1.py
#   python manage.py build_mart --start 2026-12-07 --end 2026-12-07
#
# - 다시 실행해도 된다 (같은 샘플을 지우고 새로 넣는다).
# - 이미지 파일은 실제로 만들지 않는다. DB 줄만 넣는다.
# - 장치 PC-01은 migration 0007이 넣어 둔 것을 쓴다.  [12/10 Device 삭제] 장치는 쓰지 않는다

from datetime import datetime
from zoneinfo import ZoneInfo

from django.db import transaction

from kimchi.models import (
    # AIModel, DetectionResult, Device, InferenceEvent, InspectionJob, UploadedImage, User,  [12/10 Device 삭제]
    AIModel, DetectionResult, InferenceEvent, InspectionJob, UploadedImage, User,
)

KST = ZoneInfo("Asia/Seoul")
THRESHOLD = 0.5
FOLDER = "sample_7_1"

# (Job, 상태, Event, 판정, 기록 시각 KST, [(class_id, label, confidence), ...])
SAMPLES = [
    ("J001", "SUCCESS", "E001", "NG", (8, 30), [
        (0, "나뭇잎·종이류", 0.92), (1, "플라스틱·돌·금속류", 0.81), (5, "병해·갈변", 0.34)]),
    ("J002", "SUCCESS", "E002", "OK", (9, 0), []),
    ("J003", "SUCCESS", "E003", "UNKNOWN", (9, 30), [(5, "병해·갈변", 0.40)]),
    ("J004", "FAILED", None, None, (10, 0), []),          # FastAPI 연결 실패 → 결과 없음
    ("J005", "SUCCESS", "E004", "NG", (10, 30), [(1, "플라스틱·돌·금속류", 0.77)]),
]

# device = Device.objects.get(device_code="PC-01")  [12/10 Device 삭제]
ai_model = AIModel.objects.get(model_key="kimchi_yolo_v1")
user = User.objects.filter(username="sample_worker").first() or User.objects.create_user("sample_worker")

with transaction.atomic():
    # 이전 샘플 지우기 [12/10 cascade → PROTECT 변경]
    # 검사 기록이 있는 이미지는 바로 못 지우므로(PROTECT) 검사 요청을 먼저 지운다.
    # 검사 요청을 지우면 Event → Detection은 같이 지워진다(CASCADE)
    old_images = UploadedImage.objects.filter(user=user, folder_name=FOLDER)
    InspectionJob.objects.filter(image__in=old_images).delete()
    old_images.delete()

    for job_no, status, event_no, decision, (hour, minute), detections in SAMPLES:
        recorded = datetime(2026, 12, 7, hour, minute, tzinfo=KST)        # DB에는 UTC로 저장된다
        image = UploadedImage.objects.create(
            user=user,
            # device=device,  [12/10 Device 삭제]
            folder_name=FOLDER,
            original_name=f"{job_no}.jpg",
            file_path=f"inspector/2026/12/07/{job_no}.jpg",
        )
        job = InspectionJob.objects.create(
            request_id=f"sample-7-1-{job_no}",
            user=user,
            image=image,
            status=status,
            durations_ms={"ai_http": 420, "inference": 14, "total": 510} if status == "SUCCESS"
            else {"ai_http": 3000, "total": 3010},
        )
        # 업로드·요청 시각도 검사 시각에 맞춘다 (자동으로 들어가는 "지금"을 덮어쓴다).
        # Lake는 날짜별로 나누므로, 요청과 결과가 같은 날짜여야 실제 서비스와 같은 모양이 된다
        UploadedImage.objects.filter(pk=image.pk).update(uploaded_at=recorded)
        InspectionJob.objects.filter(pk=job.pk).update(created_at=recorded)
        if event_no is None:
            continue
        event = InferenceEvent.objects.create(
            event_id=f"sample-7-1-{event_no}",
            job=job,
            ai_model=ai_model,
            decision=decision,
            threshold=THRESHOLD,
            recorded_at=recorded,
        )
        DetectionResult.objects.bulk_create(
            DetectionResult(
                inference_event=event,
                class_id=class_id,
                label=label,
                confidence=confidence,
                box=[10, 10, 110, 110],
                is_valid=confidence >= THRESHOLD,
            )
            for class_id, label, confidence in detections
        )

jobs = InspectionJob.objects.filter(request_id__startswith="sample-7-1-")
events = InferenceEvent.objects.filter(event_id__startswith="sample-7-1-")
dets = DetectionResult.objects.filter(inference_event__in=events)
count = {d: events.filter(decision=d).count() for d in ["OK", "NG", "UNKNOWN"]}
print("이미지:", UploadedImage.objects.filter(folder_name=FOLDER).count())
# print("이미지:", UploadedImage.objects.filter(folder_name=FOLDER).count(),  [12/10 Device 삭제]
#       "/ device_id:", sorted(set(UploadedImage.objects.filter(folder_name=FOLDER).values_list("device_id", flat=True))))
print("InspectionJob:", jobs.count(), "/ FAILED:", jobs.filter(status="FAILED").count())
print("InferenceEvent:", events.count())
print("DetectionResult:", dets.count(), "/ is_valid=True:", dets.filter(is_valid=True).count())
print("OK / NG / UNKNOWN:", count["OK"], "/", count["NG"], "/", count["UNKNOWN"])
print("불량 판정률:", f"{count['NG'] / (count['OK'] + count['NG']) * 100:.1f}%")