"""
김치 이물 검사 서비스 — kimchi/models.py
기준: Step 6 · 6-1 테이블 명세서 (테이블 8개 → 12/10 Device 삭제로 7개, InferenceFeedback 제외)
      Step 6 · 6-2 제약조건·인덱스 (각 클래스의 class Meta)

공통 규칙
- id 컬럼은 적지 않아도 자동 생성 (BIGINT 자동 증가). InspectionJob만 UUID로 직접 지정
- ForeignKey 이름 뒤에 _id가 붙어서 DB 컬럼이 됨  (user → user_id)
- on_delete (12/10 결정)
    PROTECT: 사용자·이미지·AI 모델 → 검사 기록이 남아 있으면 삭제할 수 없다
    CASCADE: 검사 요청 → 검사 결과 → 검출 이물 → 한 세트라서 같이 지워진다
- Device 표는 12/10 삭제하기로 함 (관련 코드는 [12/10 Device 삭제] 주석으로 남김)
"""

import uuid
from datetime import timedelta

from django.conf import settings as django_settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models import Q
from django.utils import timezone


# =============================================================================
# 1. kimchi_user — 사용자 1명
# =============================================================================
class UserManager(BaseUserManager):
    """사용자를 만들어 주는 도구 (테이블 아님). 비밀번호를 암호화해서 저장한다."""

    # 일반 작업자 만들기
    def create_user(self, username, password=None):
        if not username:
            raise ValueError("username은 필수입니다.")
        user = self.model(username=username)
        user.set_password(password)           # 비밀번호 암호화
        user.save(using=self._db)             # DB 저장
        return user

    # 관리자 만들기 (python manage.py createsuperuser 가 호출)
    def create_superuser(self, username, password=None):
        user = self.create_user(username, password)   # 작업자로 먼저 만들고
        user.is_director = True                       # 관리자로 바꿔서
        user.save(using=self._db)                     # 다시 저장
        return user


class User(AbstractBaseUser):
    # id                                       자동 생성
    # password                                 AbstractBaseUser가 만들어 줌
    username = models.CharField(max_length=150, unique=True)      # 아이디 (UK)
    is_director = models.BooleanField(default=False)              # True = 관리자
    date_joined = models.DateTimeField(default=timezone.now)      # 가입일
    password = models.CharField(max_length=255)                   #비밀 번호

    last_login = None                     # 명세서에 없는 컬럼이라 제거

    objects = UserManager()               # User.objects.create_user() 연결
    USERNAME_FIELD = "username"           # 로그인 아이디로 쓸 컬럼
    REQUIRED_FIELDS = []                  # createsuperuser가 더 물어볼 항목 없음

    # ---- Django 관리자(/admin/) 로그인용 (DB 컬럼 아님) ----
    # /admin/은 is_staff, has_perm, has_module_perms를 찾는다.
    # 컬럼을 늘리지 않고 is_director 값으로 대신 답한다.
    @property
    def is_staff(self):
        return self.is_director

    def has_perm(self, perm, obj=None):
        return self.is_director

    def has_module_perms(self, app_label):
        return self.is_director


# =============================================================================
# 2. kimchi_uploadedimage — 업로드 이미지 1장
# =============================================================================
class UploadedImage(models.Model):
    user = models.ForeignKey(User, on_delete=models.PROTECT)          # user_id (FK) 이미지를 올린 사용자는 삭제 불가
    folder_name = models.CharField(max_length=255)                    # 작업자가 선택한 폴더
    original_name = models.CharField(max_length=255)                  # 원본 파일명
    file_path = models.FileField(upload_to="uploads/", max_length=255)  # media 기준 경로
    uploaded_at = models.DateTimeField(auto_now_add=True)             # 업로드 시간
    # device = models.ForeignKey("Device", on_delete=models.PROTECT)   # device_id (FK)  [12/10 Device 삭제]

    def latest_success_event(self):
        """이 이미지의 마지막 성공 추론 결과 (없으면 None)

        목록의 decision(serializers)과 검사 API의 "이미 검사함" 판단(views)이 같이 쓴다 (S-3)
        """
        return (
            InferenceEvent.objects.filter(job__image=self, job__status="SUCCESS")
            .order_by("-recorded_at")
            .first()
        )


# =============================================================================
# 3. kimchi_aimodel — AI 모델 1개
# =============================================================================
class AIModel(models.Model):
    model_key = models.CharField(max_length=50, unique=True)          # 예: kimchi_yolo_v1 (UK)
    version = models.CharField(max_length=20)                         # 예: v1.0
    status = models.CharField(
        max_length=8,
        choices=[("ACTIVE", "ACTIVE"), ("INACTIVE", "INACTIVE")],
        default="ACTIVE",
    )

    class Meta:
        constraints = [
            # 6-2 CHECK: status는 ACTIVE, INACTIVE 중 하나
            models.CheckConstraint(
                condition=Q(status__in=["ACTIVE", "INACTIVE"]),
                name="ck_aimodel_status",
            ),
        ]


# [12/10 Device 삭제] 이미지는 PC에서 받는 것으로 설계. 아래 Device 표는 쓰지 않는다
# # =============================================================================
# # 4. kimchi_device — 검사 장치 1대
# # =============================================================================
# class Device(models.Model):
#     device_code = models.CharField(max_length=50, unique=True)        # 예: PC-01 (UK)
#     device_type = models.CharField(
#         max_length=6,
#         choices=[("PC", "PC"), ("CAMERA", "CAMERA")],
#     )
#     device_status = (models.BooleanField(default=False))
#
#     class Meta:
#         constraints = [
#             # 6-2 CHECK: device_type은 PC, CAMERA 중 하나
#             models.CheckConstraint(
#                 condition=Q(device_type__in=["PC", "CAMERA"]),
#                 name="ck_device_type",
#             ),
#         ]


# =============================================================================
# 5. kimchi_inspectionjob — 검사 요청 1회
# =============================================================================
class InspectionJob(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)  # UUID PK
    request_id = models.CharField(max_length=64, unique=True)         # 중복 클릭 방지 키 (UK)
    user = models.ForeignKey(User, on_delete=models.PROTECT)          # user_id (FK) 검사 기록이 있는 사용자는 삭제 불가
    image = models.ForeignKey(UploadedImage, on_delete=models.PROTECT)  # image_id (FK) 검사 기록이 있는 이미지는 삭제 불가
    status = models.CharField(
        max_length=7,
        choices=[("PENDING", "PENDING"), ("SUCCESS", "SUCCESS"), ("FAILED", "FAILED"), ("RUNNING", "RUNNING")],
        default="PENDING",
    )
    durations_ms = models.JSONField(null=True, blank=True)            # {"ai_http":420,"inference":14,"total":510}
    created_at = models.DateTimeField(auto_now_add=True)              # 요청 시간

    class Meta:
        constraints = [
            # 6-2 CHECK: status는 PENDING, SUCCESS, FAILED 중 하나
            models.CheckConstraint(
                condition=Q(status__in=["PENDING", "SUCCESS", "FAILED", "RUNNING"]),
                name="ck_job_status",
            ),
        ]

    @classmethod
    def fail_stale(cls, minutes=None):
        """오래된 PENDING·RUNNING을 FAILED로 바꾸고, 바꾼 건수를 돌려준다 (리뷰 3-1, 12/16 개정)

        12/16 비동기 전환으로 두 상태의 뜻이 바뀌었다.
          PENDING = 큐에서 worker를 기다리는 중 (정상)
          RUNNING = worker가 검사하는 중 (정상)
        그래서 동기 때처럼 "PENDING이면 죽은 요청"으로 볼 수 없다. minutes분이 지나도
        끝나지 않은 것만 죽은 요청으로 본다 (worker를 안 켰거나 도중에 죽은 경우).

        minutes를 생략하면 settings.INSPECT_STALE_MINUTES (기본 10분, .env로 변경).
        AI 추론은 200ms대라 10분이면 넉넉하다.

        [한계] RUNNING이 된 시각 컬럼이 없어 created_at으로 잰다 (12/16 컬럼 추가 안 하기로 결정).
               큐가 minutes분 넘게 밀리면 방금 시작한 RUNNING도 FAILED가 될 수 있다.
               그래도 worker는 계속 돌아 끝나면 SUCCESS로 덮어쓰므로 결과는 남는다.
        [한계] 서버를 켤 때만 부른다 (apps.py). 서버를 켠 채 worker만 죽으면 다음 재시작까지
               RUNNING이 남는다. 주기 실행은 Celery beat가 필요해 오늘은 하지 않았다.
        """
        if minutes is None:
            minutes = django_settings.INSPECT_STALE_MINUTES
        cutoff = timezone.now() - timedelta(minutes=minutes)
        return cls.objects.filter(
            status__in=["PENDING", "RUNNING"], created_at__lte=cutoff
        ).update(status="FAILED")


# =============================================================================
# 6. kimchi_inferenceevent — 검사 결과 1건
# =============================================================================
class InferenceEvent(models.Model):
    event_id = models.CharField(max_length=64, unique=True)           # 결과 키 (UK)
    job = models.OneToOneField(InspectionJob, on_delete=models.CASCADE)  # job_id (FK + UK) 요청 1건당 결과 1건, 요청을 지우면 같이 지워짐
    decision = models.CharField(
        max_length=7,
        choices=[("OK", "OK"), ("NG", "NG"), ("UNKNOWN", "UNKNOWN")],
    )
    threshold = models.FloatField()                                   # 판정 신뢰도 기준 (0~1)
    recorded_at = models.DateTimeField(default=timezone.now)          # 기록 시간
    ai_model = models.ForeignKey(AIModel, on_delete=models.PROTECT, db_column="model_id")   # model_id (FK) 검사 결과가 있는 모델은 삭제 불가

    class Meta:
        constraints = [
            # 6-2 CHECK: decision은 OK, NG, UNKNOWN 중 하나
            models.CheckConstraint(
                condition=Q(decision__in=["OK", "NG", "UNKNOWN"]),
                name="ck_event_decision",
            ),
            # 6-2 CHECK: threshold는 0 이상 1 이하
            models.CheckConstraint(
                condition=Q(threshold__gte=0) & Q(threshold__lte=1),
                name="ck_event_threshold_0_1",
            ),
        ]
        indexes = [
            # 6-2 INDEX: 날짜별 조회 (daily_inspection_summary)
            models.Index(fields=["recorded_at"], name="ix_event_recorded"),
            # 6-2 INDEX: 판정별 기간 조회
            models.Index(fields=["decision", "recorded_at"], name="ix_event_decision_rec"),
        ]


# =============================================================================
# 7. kimchi_detectionresult — 검출 이물 1개
# =============================================================================
class DetectionResult(models.Model):
    inference_event = models.ForeignKey(InferenceEvent, on_delete=models.CASCADE)  # inference_event_id (FK) 결과를 지우면 같이 지워짐
    class_id = models.SmallIntegerField()                             # 0~6
    label = models.CharField(max_length=50)                           # 클래스 이름
    confidence = models.FloatField()                                  # 0~1
    box = models.JSONField()                                          # [x1, y1, x2, y2] px
    is_valid = models.BooleanField()                                  # confidence ≥ threshold면 True

    class Meta:
        constraints = [
            # 6-2 CHECK: confidence는 0 이상 1 이하
            models.CheckConstraint(
                condition=Q(confidence__gte=0) & Q(confidence__lte=1),
                name="ck_det_confidence_0_1",
            ),
            # 6-2 CHECK: class_id는 0 이상 6 이하
            models.CheckConstraint(
                condition=Q(class_id__gte=0) & Q(class_id__lte=6),
                name="ck_det_class_id_0_6",
            ),
        ]
        indexes = [
            # 6-2 INDEX: 불량 유형별 집계 (daily_defect_summary)
            models.Index(fields=["class_id", "is_valid"], name="ix_det_class_valid"),
        ]


# =============================================================================
# 8. kimchi_martsnapshot — Mart 집계 실행 기록 1회
#    python manage.py build_mart 를 실행할 때마다 1줄 저장한다.
# =============================================================================
class MartSnapshot(models.Model):
    generated_at = models.DateTimeField(default=timezone.now)         # 집계 실행 시각
    source_count = models.IntegerField()                              # 집계에 쓴 원본 InferenceEvent 건수
    output_dir = models.CharField(max_length=255)                     # Mart 파일 폴더 (drf/ 기준 경로)
    summary = models.JSONField()                                      # 기간, Mart별 행 수·합계, 검증 결과

    class Meta:
        constraints = [
            # 6-2 CHECK: source_count는 0 이상
            models.CheckConstraint(
                condition=Q(source_count__gte=0),
                name="ck_mart_source_count_0",
            ),
        ]
        indexes = [
            # 6-2 INDEX: 가장 최근 집계 찾기
            models.Index(fields=["generated_at"], name="ix_mart_generated"),
        ]