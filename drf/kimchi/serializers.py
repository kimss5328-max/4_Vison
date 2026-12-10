"""
08 API 4절 Serializer 8개

- fields에는 필요한 필드만 적는다 (__all__ 안 씀).
- Serializer는 자료형·형식만 검수한다. 권한 없음, 중복, 이미지 없음 같은 오류는 views에서 처리한다.
"""

from rest_framework import serializers

# from .models import AIModel, DetectionResult, Device, InferenceEvent, UploadedImage, User  [12/10 Device 삭제]
from .models import AIModel, DetectionResult, InferenceEvent, UploadedImage, User


# -----------------------------------------------------------------------------
# 이미지
# -----------------------------------------------------------------------------
class UploadedImageSerializer(serializers.ModelSerializer):
    """2 upload_images, 3 image_list 응답의 images 1개"""

    # 브라우저가 바로 여는 주소: /media/inspector/2026/12/04/kimchi_001.jpg
    file_path = serializers.SerializerMethodField()
    # 모델 컬럼이 아니다. 이 이미지의 마지막 성공 추론 판정, 없으면 null
    decision = serializers.SerializerMethodField()

    class Meta:
        model = UploadedImage
        fields = ["id", "folder_name", "original_name", "file_path", "uploaded_at", "decision"]

    def get_file_path(self, obj):
        return obj.file_path.url if obj.file_path else None

    def get_decision(self, obj):
        event = (
            InferenceEvent.objects.filter(job__image=obj, job__status="SUCCESS")
            .order_by("-recorded_at")
            .first()
        )
        return event.decision if event else None


# -----------------------------------------------------------------------------
# 추론
# -----------------------------------------------------------------------------
class InspectRequestSerializer(serializers.Serializer):
    """4 inspect 요청: {"image_id": 1, "request_id": "req-..."}

    request_id는 선택. 화면(JS)이 보내면 그 값으로 중복 클릭을 막고, 안 보내면 서버가 만든다.
    """

    image_id = serializers.IntegerField(min_value=1)
    request_id = serializers.CharField(max_length=64, required=False)


class DetectionResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = DetectionResult
        fields = ["class_id", "label", "confidence", "box", "is_valid"]


class InferenceEventSerializer(serializers.ModelSerializer):
    """4 inspect 응답의 결과 부분 (detections 포함)"""

    detections = serializers.SerializerMethodField()

    class Meta:
        model = InferenceEvent
        fields = ["event_id", "decision", "threshold", "recorded_at", "detections"]

    def get_detections(self, obj):
        rows = obj.detectionresult_set.order_by("id")   # 저장 순서대로
        return DetectionResultSerializer(rows, many=True).data


# -----------------------------------------------------------------------------
# 회원가입 · 로그인
# -----------------------------------------------------------------------------
class SignupSerializer(serializers.Serializer):
    """5 signup: 아이디 중복은 views에서 409로 처리한다"""

    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, max_length=128)

    def create(self, validated_data):
        # create_user가 비밀번호를 암호화해서 저장한다. 가입하면 항상 작업자(is_director=False)
        return User.objects.create_user(
            username=validated_data["username"],
            password=validated_data["password"],
        )


class LoginSerializer(serializers.Serializer):
    """6 login_view 입력 검수"""

    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, max_length=128)


# -----------------------------------------------------------------------------
# 관리자 통계 (ops)
# -----------------------------------------------------------------------------
class AIModelSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIModel
        fields = ["model_key", "version", "status"]


# [12/10 Device 삭제]
# class DeviceSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = Device
#         fields = ["device_code", "device_type"]
