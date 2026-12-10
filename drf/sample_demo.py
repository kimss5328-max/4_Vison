# 관리자 페이지 확인용 가짜 데이터 (최근 7일에 날짜별로 여러 건)
#
#   넣기:   python manage.py shell < sample_demo.py
#   지우기: python manage.py shell -c "from kimchi.models import InspectionJob, UploadedImage; images = UploadedImage.objects.filter(folder_name='sample_demo'); print(InspectionJob.objects.filter(image__in=images).delete()); print(images.delete())"
#           (검사 요청을 먼저 지우고 이미지를 지운다. 검사 기록이 있는 이미지는 바로 못 지운다)
#
# - 다시 실행해도 된다 (이전 가짜 데이터를 지우고 새로 넣는다. 매번 같은 숫자가 나온다).
# - 7-1 샘플(folder_name = sample_7_1)은 건드리지 않는다.
# - 이미지 파일은 만들지 않는다. DB 줄만 넣는다.
# - 검증용 문서 숫자와 섞이므로, 7-1 재검증을 할 때는 먼저 지운다.

import random
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone

from kimchi.models import (
    # AIModel, DetectionResult, Device, InferenceEvent, InspectionJob, UploadedImage, User,  [12/10 Device 삭제]
    AIModel, DetectionResult, InferenceEvent, InspectionJob, UploadedImage, User,
)

KST = ZoneInfo("Asia/Seoul")
THRESHOLD = 0.5
FOLDER = "sample_demo"
DAYS = 7                      # 오늘 포함 최근 며칠
PER_DAY = (25, 45)            # 하루 검사 건수 범위

# model/subject8_kimchi_detection/configs/dataset.yaml 의 names
LABELS = {
    0: "나뭇잎·종이류", 1: "플라스틱·돌·금속류", 2: "나뭇가지류", 3: "벌레류",
    4: "고무장갑", 5: "병해·갈변", 6: "파·고추",
}
CLASS_IDS = [0, 1, 2, 3, 5, 6]                 # 가짜 데이터에 넣을 불량 유형 (4번 고무장갑은 넣지 않는다)
CLASS_WEIGHTS = [30, 22, 18, 8, 14, 8]         # CLASS_IDS 순서대로, 유형마다 나오는 빈도를 다르게

random.seed(20261209)         # 실행할 때마다 같은 숫자가 나오게

# device = Device.objects.get(device_code="PC-01")  [12/10 Device 삭제]
ai_model = AIModel.objects.get(model_key="kimchi_yolo_v1")
user = User.objects.filter(username="sample_worker").first() or User.objects.create_user("sample_worker")
today = timezone.localdate()

with transaction.atomic():
    # 이전 가짜 데이터 지우기 [12/10 cascade → PROTECT 변경]
    # 검사 기록이 있는 이미지는 바로 못 지우므로(PROTECT) 검사 요청을 먼저 지운다.
    # 검사 요청을 지우면 Event → Detection은 같이 지워진다(CASCADE)
    old_images = UploadedImage.objects.filter(user=user, folder_name=FOLDER)
    InspectionJob.objects.filter(image__in=old_images).delete()
    old_images.delete()

    n = 0
    for back in range(DAYS - 1, -1, -1):
        day = today - timedelta(days=back)
        count = random.randint(*PER_DAY)
        for i in range(count):
            n += 1
            # 08:00 ~ 17:59 사이 (오늘은 지금 시각을 넘지 않게)
            recorded = datetime.combine(day, time(random.randint(8, 17), random.randint(0, 59)), tzinfo=KST)
            recorded = min(recorded, timezone.now())

            # 하루의 처음 6건은 유형마다 NG 1건씩 → 모든 날짜에 모든 유형이 1건 이상 나온다
            forced_class = CLASS_IDS[i] if i < len(CLASS_IDS) else None
            decision = "NG" if forced_class is not None else random.choices(["OK", "NG", "UNKNOWN"], weights=[80, 14, 6])[0]
            image = UploadedImage.objects.create(
                user=user, folder_name=FOLDER,  # device=device,  [12/10 Device 삭제]
                original_name=f"demo_{n:04d}.jpg", file_path=f"inspector/demo/demo_{n:04d}.jpg",
            )
            job = InspectionJob.objects.create(
                request_id=f"sample-demo-{n:04d}", user=user, image=image, status="SUCCESS",
                durations_ms={"ai_http": 400, "inference": random.randint(11, 22), "total": 480},
            )
            # 업로드·요청 시각도 검사 시각에 맞춘다 (Lake는 날짜별로 나누므로 같은 날짜여야 한다)
            UploadedImage.objects.filter(pk=image.pk).update(uploaded_at=recorded)
            InspectionJob.objects.filter(pk=job.pk).update(created_at=recorded)
            event = InferenceEvent.objects.create(
                event_id=f"sample-demo-e{n:04d}", job=job, ai_model=ai_model,
                decision=decision, threshold=THRESHOLD, recorded_at=recorded,
            )

            # NG: 기준을 넘는 검출 1~3개 / UNKNOWN: 기준 미만 검출 1개 / OK: 검출 없음
            if decision == "NG":
                confidences = [round(random.uniform(0.55, 0.97), 2) for _ in range(random.choice([1, 2, 2, 3]))]
            elif decision == "UNKNOWN":
                confidences = [round(random.uniform(0.15, 0.49), 2)]
            else:
                confidences = []
            for k, confidence in enumerate(confidences):
                if k == 0 and forced_class is not None:
                    class_id = forced_class
                else:
                    class_id = random.choices(CLASS_IDS, weights=CLASS_WEIGHTS)[0]
                DetectionResult.objects.create(
                    inference_event=event, class_id=class_id, label=LABELS[class_id],
                    confidence=confidence, box=[10, 10, 110, 110], is_valid=confidence >= THRESHOLD,
                )

events = InferenceEvent.objects.filter(event_id__startswith="sample-demo-")
print("가짜 검사 결과:", events.count(), "건 /", DAYS, "일")
for d in ["OK", "NG", "UNKNOWN"]:
    print(" ", d, events.filter(decision=d).count())
valid = DetectionResult.objects.filter(inference_event__in=events, is_valid=True)
print("기준 통과 검출:", valid.count())
for class_id in CLASS_IDS:
    print(" ", class_id, LABELS[class_id], valid.filter(class_id=class_id).count())