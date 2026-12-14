import requests
from django.conf import settings
from rest_framework.exceptions import APIException

# AI 서버 응답을 기다리는 최대 시간(초)
TIMEOUT_SEC = 5


class ApiError(APIException):
    """오류 응답을 {"error": {"code", "message"}} 형식 하나로 통일"""

    def __init__(self, status_code, code, message):
        self.status_code = status_code
        super().__init__({"error": {"code": code, "message": message}})


def _call_ai(method, path, **kwargs):
    """AI 서버 호출 공통 함수 — 실패 유형별로 ApiError를 발생시킴"""
    url = f"{settings.AI_SERVICE_URL}{path}"
    try:
        res = requests.request(method, url, timeout=TIMEOUT_SEC, **kwargs)
    except requests.ConnectionError:
        raise ApiError(503, "AI_SERVER_DOWN", "AI 서버에 연결할 수 없습니다")
    except requests.Timeout:
        raise ApiError(504, "AI_TIMEOUT", f"AI 서버가 {TIMEOUT_SEC}초 안에 응답하지 않았습니다")
    except requests.RequestException:
        # 위 두 가지 말고 남는 requests 오류(잘못된 URL 등) — 500 대신 502로 내보낸다
        raise ApiError(502, "AI_BAD_RESPONSE", "AI 서버 요청에 실패했습니다")

    if not res.ok:
        raise ApiError(502, "AI_BAD_RESPONSE", f"AI 서버 오류 응답 (HTTP {res.status_code})")
    try:
        return res.json()
    except ValueError:
        raise ApiError(502, "AI_BAD_RESPONSE", "AI 서버 응답이 JSON이 아닙니다")


def check_health():
    """AI 서버 상태 확인"""
    return _call_ai("GET", "/health")


def request_predict(image):
    """업로드된 이미지를 AI 서버 /predict로 보내고 결과 JSON을 받음"""
    files = {"file": (image.name, image.read(), image.content_type)}
    return _call_ai("POST", "/predict", files=files)