import requests
from django.conf import settings
from rest_framework.exceptions import APIException

# AI 서버 응답을 기다리는 최대 시간(초)
TIMEOUT_SEC = 5          # 추론(/predict)
HEALTH_TIMEOUT_SEC = 2   # 상태 확인(/health) — 관리자 통계가 AI 서버 때문에 오래 기다리지 않게


class ApiError(APIException):
    """오류 응답을 {"error": {"code", "message"}} 형식 하나로 통일"""

    def __init__(self, status_code, code, message):
        self.status_code = status_code
        super().__init__({"error": {"code": code, "message": message}})


def _ai_error_code(res):
    """AI 서버 오류 응답 {"error": {"code"}}에서 code를 꺼냄 — 형식이 다르면 빈 문자열"""
    try:
        code = res.json()["error"]["code"]
    except (ValueError, KeyError, TypeError):
        return ""
    return f" {code}" if isinstance(code, str) and code else ""


def _call_ai(method, path, timeout=TIMEOUT_SEC, **kwargs):
    """AI 서버 호출 공통 함수 — 실패 유형별로 ApiError를 발생시킴"""
    url = f"{settings.AI_SERVICE_URL}{path}"
    try:
        res = requests.request(method, url, timeout=timeout, **kwargs)
    except requests.ConnectionError:
        raise ApiError(503, "AI_SERVER_DOWN", "AI 서버에 연결할 수 없습니다")
    except requests.Timeout:
        raise ApiError(504, "AI_TIMEOUT", f"AI 서버가 {timeout}초 안에 응답하지 않았습니다")
    except requests.RequestException:
        # 위 두 가지 말고 남는 requests 오류(잘못된 URL 등) — 500 대신 502로 내보낸다
        raise ApiError(502, "AI_BAD_RESPONSE", "AI 서버 요청에 실패했습니다")

    if not res.ok:
        # AI 서버가 보낸 오류 코드(NOT_IMAGE 등)를 메시지에 붙여 원인을 바로 알 수 있게 함
        raise ApiError(502, "AI_BAD_RESPONSE", f"AI 서버 오류 응답 (HTTP {res.status_code}{_ai_error_code(res)})")
    try:
        return res.json()
    except ValueError:
        raise ApiError(502, "AI_BAD_RESPONSE", "AI 서버 응답이 JSON이 아닙니다")


def check_health():
    """AI 서버 상태 확인"""
    return _call_ai("GET", "/health", timeout=HEALTH_TIMEOUT_SEC)


def request_predict(image, job_id=None):
    """업로드된 이미지를 AI 서버 /predict로 보내고 결과 JSON을 받음
    job_id: InspectionJob.id — 있으면 X-Job-Id 헤더로 보내 AI 서버 로그와 같은 ID로 잇는다 (12/16 TODO 31·규약 8-4)"""
    files = {"file": (image.name, image.read(), image.content_type)}
    headers = {"X-Job-Id": str(job_id)} if job_id else None   # (12/16) 없으면 헤더 없이 (기존과 같음)
    return _call_ai("POST", "/predict", files=files, headers=headers)
