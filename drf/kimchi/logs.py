"""
파이프라인 로그 — JSON 한 줄 (12/16 로그 구조 적용, 로그구조_20261216.md 1·2절)

- 데이터가 django → redis → worker → AI 서버 → DB로 이동하다 어디서 문제가 났는지 찾는 용도
- 모든 줄에 job_id. 같은 job_id로 grep하면 django·worker·fastapi 로그가 한 흐름으로 모인다
- 실패는 오류 코드(error_code)와 구간(stage)만 남긴다. 코드는 04 API 명세서 공통 오류 표 그대로
- 토큰·비밀번호·쿠키·이미지 내용·파일 경로는 넣지 않는다
"""

import json
import logging

from django.utils import timezone

from ai_gateway.services import ApiError

_logger = logging.getLogger("kimchi.pipeline")


def error_code_of(exc):
    """예외에서 오류 코드 문자열만 꺼낸다. ApiError가 아니면 UNKNOWN

    ApiError 안의 코드는 ErrorDetail 객체라서 그대로 찍으면 ErrorDetail(string=...)이 된다 → str()
    """
    if isinstance(exc, ApiError):
        try:
            return str(exc.detail["error"]["code"])
        except (KeyError, TypeError):
            pass
    return "UNKNOWN"


def log_event(component, event, job_id, level=logging.INFO, **values):
    """로그 한 줄 출력. 값이 None인 항목은 뺀다.

    로그를 만들다 오류가 나도 검사 처리(202·503 응답, 워커 작업)는 멈추지 않는다.
    """
    try:
        line = {
            "timestamp": timezone.localtime().isoformat(timespec="milliseconds"),  # 한국 시간 +09:00
            "level": logging.getLevelName(level),
            "component": component,
            "event": event,
            "job_id": str(job_id),
        }
        line.update({key: value for key, value in values.items() if value is not None})
        _logger.log(level, json.dumps(line, ensure_ascii=False, default=str))
    except Exception:
        _logger.warning("log_event 실패 event=%s job_id=%s", event, job_id)
