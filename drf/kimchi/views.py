"""
kimchi 앱 views — 08 API 명세서 2절 함수 9개

| No | 함수            | URL                   | 메서드 | 권한   |
| 1  | inspector       | /inspector/           | GET    | 누구나 |
| 2  | upload_images   | /inspector/images/    | POST   | 로그인 |  ImageView.post
| 3  | image_list      | /inspector/images/    | GET    | 로그인 |  ImageView.get
| 4  | inspect         | /inspector/inspect/   | POST   | 로그인 |
| 5  | signup          | /accounts/signup/     | POST   | 누구나 |
| 6  | login_view      | /accounts/login/      | POST   | 누구나 |
| 7  | logout_view     | /accounts/logout/     | POST   | 로그인 |
| 8  | dashboard       | /dashboard/           | GET    | 관리자 |
| 9  | dashboard_stats | /dashboard/stats/     | GET    | 관리자 |

오류는 ApiError(상태 코드, 코드, 메시지)로 낸다 → {"error": {"code", "message"}}
"""

import mimetypes
import os
import uuid
from collections import Counter
from datetime import date, datetime, time, timedelta
from time import perf_counter
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, FloatField
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Cast, TruncDate
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.template import TemplateDoesNotExist
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import exceptions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView, exception_handler

from ai_gateway.services import ApiError, check_health, request_predict

from .models import (
    AIModel,
    DetectionResult,
    Device,
    InferenceEvent,
    InspectionJob,
    UploadedImage,
    User,
)
from .serializers import (
    AIModelSerializer,
    DeviceSerializer,
    InferenceEventSerializer,
    InspectRequestSerializer,
    LoginSerializer,
    SignupSerializer,
    UploadedImageSerializer,
)

KST = ZoneInfo("Asia/Seoul")
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp"}


# =============================================================================
# 공통: 오류 형식 (settings.py REST_FRAMEWORK["EXCEPTION_HANDLER"]가 이 함수를 쓴다)
# =============================================================================
def _error(status_code, code, message):
    return Response({"error": {"code": code, "message": message}}, status=status_code)


def _first_message(detail):
    """Serializer 검수 오류에서 첫 메시지 하나만 꺼낸다. 예: 'username: This field is required.'"""
    if isinstance(detail, dict):
        key, value = next(iter(detail.items()))
        message = _first_message(value)
        return message if key == "non_field_errors" else f"{key}: {message}"
    if isinstance(detail, list) and detail:
        return _first_message(detail[0])
    return str(detail)


def api_exception_handler(exc, context):
    """모든 API 오류를 {"error": {"code", "message"}}로 통일한다 (08 API 5절 공통 오류 응답)"""
    if isinstance(exc, ApiError):                     # views에서 낸 오류: 이미 이 형식
        return exception_handler(exc, context)
    if isinstance(exc, (exceptions.NotAuthenticated, exceptions.AuthenticationFailed)):
        return _error(401, "LOGIN_REQUIRED", "로그인이 필요합니다")
    if isinstance(exc, exceptions.PermissionDenied):
        message = str(exc.detail)
        if "CSRF" in message:
            message = "CSRF 토큰이 없거나 틀렸습니다 (헤더 X-CSRFToken 확인)"
        return _error(403, "FORBIDDEN", message)
    if isinstance(exc, (exceptions.ValidationError, exceptions.ParseError)):
        return _error(400, "INVALID_INPUT", _first_message(exc.detail))
    if isinstance(exc, exceptions.MethodNotAllowed):
        return _error(405, "METHOD_NOT_ALLOWED", str(exc.detail))
    response = exception_handler(exc, context)        # 그 밖의 DRF 오류도 같은 형식으로
    if response is not None:
        code = getattr(exc, "default_code", "ERROR").upper()
        response.data = {"error": {"code": code, "message": _first_message(response.data)}}
    return response


class IsDirector(BasePermission):
    """관리자(is_director = True)만 허용. 비로그인 401, 작업자 403"""

    message = "관리자만 사용할 수 있습니다"

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_director)


def _render_page(request, template, context, title):
    """HTML 화면. 템플릿은 화면 담당이 만든다. 아직 없으면 임시 안내 페이지를 보여준다."""
    try:
        return render(request, template, context)
    except TemplateDoesNotExist:
        return HttpResponse(f"<h1>{title}</h1><p>{template} 템플릿을 아직 만들지 않았습니다.</p>")


# =============================================================================
# 1. inspector — 사용자 페이지 (HTML)
# =============================================================================
@ensure_csrf_cookie
def inspector(request):
    """사용자 페이지 HTML. 관리자면 admin_btn을 보여준다."""
    user = request.user
    context = {
        "username": user.username if user.is_authenticated else None,
        "is_director": user.is_authenticated and user.is_director,
    }
    return _render_page(request, "kimchi/inspector.html", context, "사용자 페이지")


# =============================================================================
# 2·3. ImageView — 이미지 업로드(POST) · 목록(GET)
# =============================================================================
class ImageView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """3 image_list: 로그인한 사용자가 올린 이미지 목록 (?folder_name= 선택)"""
        images = UploadedImage.objects.filter(user=request.user).order_by("id")
        folder_name = request.query_params.get("folder_name")
        if folder_name:
            images = images.filter(folder_name=folder_name)
        data = UploadedImageSerializer(images, many=True).data
        return Response({"count": len(data), "images": data})

    def post(self, request):
        """2 upload_images: 폴더 이미지를 media/inspector/YYYY/MM/DD/에 저장하고 1장마다 1줄 저장"""
        files = request.FILES.getlist("images")
        if not files:
            raise ApiError(400, "FILE_REQUIRED", "form-data의 images 필드에 이미지를 넣어 주세요")

        folder_name = (request.data.get("folder_name") or "").strip()
        if not folder_name or len(folder_name) > 255:
            raise ApiError(400, "INVALID_INPUT", "folder_name을 1~255자로 넣어 주세요")

        # 하나라도 이미지가 아니면 아무것도 저장하지 않는다
        for f in files:
            ext = os.path.splitext(f.name)[1].lower()
            if ext not in IMAGE_EXTENSIONS or not (f.content_type or "").startswith("image/"):
                raise ApiError(400, "NOT_IMAGE", f"이미지 파일이 아닙니다: {f.name}")

        # 저장 폴더를 여기서 정한다 (models.py upload_to는 그대로 둠)
        day_dir = timezone.localdate().strftime("inspector/%Y/%m/%d")
        with transaction.atomic():
            saved = []
            for f in files:
                name = os.path.basename(f.name)[:200]
                stored_path = default_storage.save(f"{day_dir}/{name}", f)  # 이름이 겹치면 뒤에 문자가 붙음
                saved.append(UploadedImage.objects.create(
                    user=request.user,
                    folder_name=folder_name,
                    original_name=name,
                    file_path=stored_path,
                ))

        data = UploadedImageSerializer(saved, many=True).data
        return Response({"count": len(data), "images": data}, status=status.HTTP_201_CREATED)


# =============================================================================
# 4. inspect — 추론 (ai_btn)
# =============================================================================
def _elapsed_ms(start):
    return round((perf_counter() - start) * 1000, 1)


def _latest_success_event(image):
    """이 이미지의 마지막 성공 추론 결과 (없으면 None)"""
    return (
        InferenceEvent.objects.filter(job__image=image, job__status="SUCCESS")
        .order_by("-recorded_at")
        .first()
    )


def _read_image_for_ai(image):
    """저장된 이미지 파일을 AI 서버로 보낼 수 있는 업로드 파일 형태로 만든다"""
    try:
        with image.file_path.open("rb") as f:
            content = f.read()
    except FileNotFoundError:
        raise ApiError(404, "IMAGE_NOT_FOUND", "이미지 파일이 서버에 없습니다")
    content_type = mimetypes.guess_type(image.original_name)[0] or "application/octet-stream"
    return SimpleUploadedFile(image.original_name, content, content_type=content_type)


def _parse_detections(raw, threshold):
    """AI 서버 detections를 검사하고 is_valid를 붙인다. 형식이 틀리면 ValueError"""
    if not isinstance(raw, list):
        raise ValueError("detections가 목록이 아님")

    def is_number(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool)

    parsed = []
    for d in raw:
        box = d["box"]
        if not (isinstance(box, list) and len(box) == 4 and all(is_number(v) for v in box)):
            raise ValueError("box는 숫자 4개 [x1, y1, x2, y2]")
        confidence = float(d["confidence"])
        parsed.append({
            "class_id": int(d["class_id"]),       # AI 서버 번호 그대로 (0~6은 DB CHECK가 확인)
            "label": str(d["label"])[:50],
            "confidence": confidence,
            "box": box,                          # 원본 픽셀 좌표 그대로
            "is_valid": confidence >= threshold,
        })
    return parsed


def _decide(detections):
    """08 API 4번 7단계 판정 규칙"""
    if any(d["is_valid"] for d in detections):
        return "NG"        # 기준 통과 검출이 있으면 NG
    if not detections:
        return "OK"        # 검출이 없으면 OK
    return "UNKNOWN"       # 검출은 있지만 모두 기준 미만


def _inspect_response(event, already_inspected):
    """inspect 응답 (201·200 형식 같음)"""
    data = {"already_inspected": already_inspected}
    data.update(InferenceEventSerializer(event).data)

    valid = [d for d in data["detections"] if d["is_valid"]]
    counts = Counter((d["class_id"], d["label"]) for d in valid)
    data["class_list"] = [
        {"class_id": class_id, "label": label, "count": n}
        for (class_id, label), n in sorted(counts.items())
    ]
    total = len(valid)
    data["class_all"] = {
        "total": total,
        "message": f"이물 {total}개가 검출되었습니다" if total else "이물이 없습니다",
    }
    return data


def _mark_failed(job, durations):
    job.status = "FAILED"
    job.durations_ms = durations
    job.save(update_fields=["status", "durations_ms"])


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def inspect(request):
    started = perf_counter()

    # 2. 입력 검수
    serializer = InspectRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    image = UploadedImage.objects.filter(
        id=serializer.validated_data["image_id"], user=request.user
    ).first()
    if image is None:
        raise ApiError(404, "IMAGE_NOT_FOUND", "이미지가 없습니다")

    # 3. 이미 성공한 추론이 있으면 저장된 결과를 200으로
    saved = _latest_success_event(image)
    if saved:
        return Response(_inspect_response(saved, already_inspected=True), status=status.HTTP_200_OK)

    upload = _read_image_for_ai(image)

    # 4. InspectionJob PENDING 저장. request_id는 화면이 보내면 그 값, 없으면 서버가 만든다.
    #    같은 request_id가 또 오면 UK 위반 → 409 DUPLICATE_REQUEST (중복 클릭 방지, REQ-INS-02)
    request_id = serializer.validated_data.get("request_id") or f"req-{uuid.uuid4()}"
    try:
        with transaction.atomic():
            job = InspectionJob.objects.create(request_id=request_id, user=request.user, image=image)
    except IntegrityError:
        raise ApiError(409, "DUPLICATE_REQUEST", "같은 요청이 이미 처리 중이거나 처리되었습니다")

    # 5·6. AI 서버 호출. 실패하면 FAILED로 바꾸고 502·503·504 그대로 응답
    ai_started = perf_counter()
    try:
        result = request_predict(upload)
    except ApiError:
        _mark_failed(job, {"ai_http": _elapsed_ms(ai_started), "total": _elapsed_ms(started)})
        raise
    ai_http_ms = _elapsed_ms(ai_started)

    # 7·8. 판정하고 InferenceEvent 1줄 + DetectionResult N줄 저장, Job SUCCESS
    threshold = settings.INSPECT_THRESHOLD
    try:
        ai_model = AIModel.objects.filter(model_key=result.get("model_key")).first()
        if ai_model is None:
            raise ValueError(f"등록되지 않은 model_key: {result.get('model_key')}")
        detections = _parse_detections(result.get("detections"), threshold)

        with transaction.atomic():
            event = InferenceEvent.objects.create(
                event_id=f"evt-{uuid.uuid4()}",
                job=job,
                ai_model=ai_model,
                decision=_decide(detections),
                threshold=threshold,
            )
            DetectionResult.objects.bulk_create(
                DetectionResult(inference_event=event, **d) for d in detections
            )
            job.status = "SUCCESS"
            job.durations_ms = {
                "ai_http": ai_http_ms,
                "inference": result.get("inference_ms"),
                "total": _elapsed_ms(started),
            }
            job.save(update_fields=["status", "durations_ms"])
    except (KeyError, TypeError, ValueError, IntegrityError, AttributeError) as e:
        _mark_failed(job, {"ai_http": ai_http_ms, "total": _elapsed_ms(started)})
        raise ApiError(502, "AI_BAD_RESPONSE", f"AI 서버 응답을 저장할 수 없습니다 ({e})")

    # 9. 결과 응답
    return Response(_inspect_response(event, already_inspected=False), status=status.HTTP_201_CREATED)


# =============================================================================
# 5. signup — 회원가입 (reg_account)
# =============================================================================
@api_view(["POST"])
@permission_classes([AllowAny])
def signup(request):
    serializer = SignupSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    if User.objects.filter(username=serializer.validated_data["username"]).exists():
        raise ApiError(409, "USERNAME_TAKEN", "이미 사용 중인 아이디입니다")
    try:
        user = serializer.save()
    except IntegrityError:  # 거의 동시에 같은 아이디로 가입한 경우
        raise ApiError(409, "USERNAME_TAKEN", "이미 사용 중인 아이디입니다")

    return Response({"username": user.username, "is_director": user.is_director},
                    status=status.HTTP_201_CREATED)


# =============================================================================
# 6. login_view · 7. logout_view — 로그인 · 로그아웃 (세션)
# =============================================================================
@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    serializer = LoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    user = authenticate(
        request._request,
        username=serializer.validated_data["username"],
        password=serializer.validated_data["password"],
    )
    if user is None:
        raise ApiError(401, "LOGIN_FAILED", "아이디 또는 비밀번호가 틀렸습니다")

    login(request._request, user)  # 세션 생성. CSRF 토큰도 새로 바뀐다 → 화면은 새로고침
    return Response({"username": user.username, "is_director": user.is_director})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout_view(request):
    logout(request._request)
    return Response({"message": "로그아웃되었습니다"})


# =============================================================================
# 8. dashboard — 관리자 페이지 (HTML)
# =============================================================================
@ensure_csrf_cookie
def dashboard(request):
    """로그인 안 했으면 /inspector/로 이동, 작업자면 403 FORBIDDEN"""
    if not request.user.is_authenticated:
        return redirect("kimchi:inspector")
    if not request.user.is_director:
        return JsonResponse(
            {"error": {"code": "FORBIDDEN", "message": "관리자만 사용할 수 있습니다"}}, status=403
        )
    return _render_page(request, "kimchi/dashboard.html",
                        {"username": request.user.username}, "관리자 페이지")


# =============================================================================
# 9. dashboard_stats — 관리자 통계
#    지금은 운영 DB에서 바로 집계한다. 응답 키는 05 문서 5-5 Mart 컬럼명과 같다.
#    Mart(daily_inspection_summary, daily_defect_summary)가 생기면
#    _inspection_summary, _defect_summary 안에서 Mart를 읽도록만 바꾼다.
# =============================================================================
def _parse_period(params):
    """?start=&end= (YYYY-MM-DD). 없으면 오늘(KST)까지 최근 7일"""
    today = timezone.localdate()
    try:
        end = date.fromisoformat(params["end"]) if params.get("end") else today
        start = date.fromisoformat(params["start"]) if params.get("start") else end - timedelta(days=6)
    except ValueError:
        raise ApiError(400, "INVALID_INPUT", "start, end는 YYYY-MM-DD 형식으로 넣어 주세요")
    if start > end:
        raise ApiError(400, "INVALID_INPUT", "start가 end보다 늦습니다")
    if (end - start).days > 365:
        raise ApiError(400, "INVALID_INPUT", "기간은 최대 366일입니다")
    return start, end


def _kst_range(start, end):
    """KST 날짜 start ~ end를 시각 범위 [start 00:00, end+1 00:00)로"""
    return (
        datetime.combine(start, time.min, tzinfo=KST),
        datetime.combine(end + timedelta(days=1), time.min, tzinfo=KST),
    )


def _inspection_summary(start, end):
    """daily_inspection_summary: 날짜(KST)별 OK·NG·UNKNOWN 수, 전체 수, 평균 추론 시간"""
    lo, hi = _kst_range(start, end)
    events = (
        InferenceEvent.objects.filter(recorded_at__gte=lo, recorded_at__lt=hi)
        .annotate(day=TruncDate("recorded_at", tzinfo=KST))
    )

    counts = {}
    for row in events.values("day", "decision").annotate(n=Count("id")):
        counts.setdefault(row["day"], {})[row["decision"]] = row["n"]

    avgs = {
        row["day"]: row["avg"]
        for row in events.values("day").annotate(
            avg=Avg(Cast(KeyTextTransform("inference", "job__durations_ms"), FloatField()))
        )
    }

    rows = []
    day = start
    while day <= end:  # 데이터가 없는 날은 0으로 채운다
        c = counts.get(day, {})
        ok, ng, unknown = c.get("OK", 0), c.get("NG", 0), c.get("UNKNOWN", 0)
        avg = avgs.get(day)
        rows.append({
            "date": day.isoformat(),
            "ok_count": ok,
            "ng_count": ng,
            "unknown_count": unknown,
            "total_count": ok + ng + unknown,
            "avg_inference_ms": round(avg, 1) if avg is not None else None,
        })
        day += timedelta(days=1)
    return rows


def _defect_summary(start, end):
    """daily_defect_summary: 날짜(KST) + 클래스별 is_valid=True 검출 수"""
    lo, hi = _kst_range(start, end)
    rows = (
        DetectionResult.objects.filter(
            is_valid=True,
            inference_event__recorded_at__gte=lo,
            inference_event__recorded_at__lt=hi,
        )
        .annotate(day=TruncDate("inference_event__recorded_at", tzinfo=KST))
        .values("day", "class_id", "label")
        .annotate(detect_count=Count("id"))
        .order_by("day", "class_id")
    )
    return [
        {"date": r["day"].isoformat(), "class_id": r["class_id"], "label": r["label"],
         "detect_count": r["detect_count"]}
        for r in rows
    ]


def _ai_server_status():
    try:
        check_health()
        return "ok"
    except ApiError:
        return "down"


@api_view(["GET"])
@permission_classes([IsDirector])
def dashboard_stats(request):
    start, end = _parse_period(request.query_params)
    today = timezone.localdate()

    return Response({
        "today": _inspection_summary(today, today)[0],                 # A-4
        "daily": _inspection_summary(start, end),                      # A-5
        "defects": _defect_summary(start, end),                        # A-6
        "ops": {                                                       # A-7
            "models": AIModelSerializer(AIModel.objects.order_by("id"), many=True).data,
            "devices": DeviceSerializer(Device.objects.order_by("id"), many=True).data,
            "ai_server": _ai_server_status(),
        },
    })
