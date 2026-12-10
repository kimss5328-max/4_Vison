# 과부하 테스트 1: 검사 결과를 많이 넣는다 (기본 10만 건, 최근 90일)
#
#   넣기:   python manage.py shell < load_data.py
#   건수 바꾸기: LOAD_EVENTS=300000 LOAD_DAYS=180 python manage.py shell < load_data.py
#   지우기: python manage.py shell -c "from kimchi.models import InspectionJob, UploadedImage; images = UploadedImage.objects.filter(folder_name='sample_load'); print(InspectionJob.objects.filter(image__in=images).delete()[0]); print(images.delete()[0])"
#           (검사 요청을 먼저 지우고 이미지를 지운다. 검사 기록이 있는 이미지는 바로 못 지운다)
#
# - 다시 실행하면 이전 과부하 데이터를 지우고 새로 넣는다.
# - sample_7_1, sample_demo 데이터는 건드리지 않는다.
# - 이미지 파일은 만들지 않는다. DB 줄만 넣는다.
# - 본인 PC의 개발 DB에서만 실행한다. 통계 숫자가 전부 바뀐다.

import os
import random
import time as clock
import uuid
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone

from kimchi.models import (
    # AIModel, DetectionResult, Device, InferenceEvent, InspectionJob, UploadedImage, User,  [12/10 Device 삭제]
    AIModel, DetectionResult, InferenceEvent, InspectionJob, UploadedImage, User,
)

EVENTS = int(os.getenv("LOAD_EVENTS", "100000"))
DAYS = int(os.getenv("LOAD_DAYS", "90"))
BATCH = 5000
FOLDER = "sample_load"
THRESHOLD = 0.5
KST = ZoneInfo("Asia/Seoul")
LABELS = {0: "나뭇잎·종이류", 1: "플라스틱·돌·금속류", 2: "나뭇가지류", 3: "벌레류", 5: "병해·갈변", 6: "파·고추"}
CLASS_IDS = list(LABELS)

random.seed(1)
# device = Device.objects.get(device_code="PC-01")  [12/10 Device 삭제]
ai_model = AIModel.objects.get(model_key="kimchi_yolo_v1")
user = User.objects.filter(username="sample_worker").first() or User.objects.create_user("sample_worker")
today = timezone.localdate()
now = timezone.now()
run = uuid.uuid4().hex[:8]          # request_id, event_id가 이전 실행과 겹치지 않게

started = clock.time()
old = UploadedImage.objects.filter(user=user, folder_name=FOLDER)
if old.exists():
    print("이전 과부하 데이터를 지우는 중...")
    # 검사 기록이 있는 이미지는 바로 못 지우므로(PROTECT) 검사 요청을 먼저 지운다. [12/10 cascade → PROTECT 변경]
    # 검사 요청을 지우면 Event → Detection은 같이 지워진다(CASCADE)
    InspectionJob.objects.filter(image__in=old).delete()
    old.delete()

done = 0
while done < EVENTS:
    size = min(BATCH, EVENTS - done)
    with transaction.atomic():
        images = UploadedImage.objects.bulk_create([
            UploadedImage(user=user, folder_name=FOLDER,  # device=device,  [12/10 Device 삭제]
                          original_name=f"load_{done + i}.jpg", file_path=f"inspector/load/{done + i}.jpg")
            for i in range(size)
        ])
        jobs = InspectionJob.objects.bulk_create([
            InspectionJob(request_id=f"load-{run}-{done + i}", user=user, image=images[i], status="SUCCESS",
                          durations_ms={"ai_http": 400, "inference": random.randint(11, 22), "total": 480})
            for i in range(size)
        ])
        events = []
        for i in range(size):
            day = today - timedelta(days=random.randrange(DAYS))
            recorded = datetime.combine(day, time(random.randint(8, 17), random.randint(0, 59)), tzinfo=KST)
            events.append(InferenceEvent(
                event_id=f"load-{run}-e{done + i}", job=jobs[i], ai_model=ai_model,
                decision=random.choices(["OK", "NG", "UNKNOWN"], weights=[85, 10, 5])[0],
                threshold=THRESHOLD, recorded_at=min(recorded, now),
            ))
        events = InferenceEvent.objects.bulk_create(events)
        detections = []
        for event in events:
            if event.decision == "NG":
                confidences = [round(random.uniform(0.55, 0.97), 2) for _ in range(random.choice([1, 2, 2, 3]))]
            elif event.decision == "UNKNOWN":
                confidences = [round(random.uniform(0.15, 0.49), 2)]
            else:
                confidences = []
            for confidence in confidences:
                class_id = random.choice(CLASS_IDS)
                detections.append(DetectionResult(
                    inference_event=event, class_id=class_id, label=LABELS[class_id],
                    confidence=confidence, box=[10, 10, 110, 110], is_valid=confidence >= THRESHOLD,
                ))
        DetectionResult.objects.bulk_create(detections)
    done += size
    print(f"  {done:,} / {EVENTS:,}")

print(f"넣은 검사 결과 {EVENTS:,}건, 기간 {DAYS}일, 걸린 시간 {clock.time() - started:.1f}초")
print("테이블 전체 행 수:",
      "이미지", f"{UploadedImage.objects.count():,}", "/",
      "결과", f"{InferenceEvent.objects.count():,}", "/",
      "검출", f"{DetectionResult.objects.count():,}")
