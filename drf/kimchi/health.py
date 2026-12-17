"""
Django 상태 확인 — GET /health/ (12-2 1절, TODO ① 실험 준비)

- Django가 PostgreSQL·Redis에 **지금** 닿는지만 본다. AI 서버는 보지 않는다
  (AI 서버 확인은 `/api/ai/health/`(API-10), AI 서버 자신의 확인은 FastAPI `/health`)
- 비밀번호·접속 주소·예외 내용은 응답에 넣지 않는다 (규약 8절). 돌려주는 값은 ok / fail 뿐이고,
  원인은 서버 로그에만 남긴다
- Redis는 1초 안에 답이 없으면 fail로 본다. Celery 기본값은 브로커가 죽으면 재시도하느라
  8초 가까이 걸려서(12/17 redis-down 실험 7,757ms) 상태 확인에는 쓸 수 없다
"""

import logging

import redis
from django.conf import settings
from django.db import connections

_logger = logging.getLogger("kimchi")

REDIS_TIMEOUT_SEC = 1


def _check_db():
    """기본 DB에 SELECT 1을 보내본다"""
    try:
        with connections["default"].cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception as exc:
        # 예외 종류와 짧은 메시지만 남긴다 (비밀번호는 예외 메시지에 들어가지 않는다)
        _logger.warning("health: PostgreSQL 확인 실패 — %s: %s", type(exc).__name__, str(exc)[:200])
        return False
    return True


def _check_redis():
    """Celery 브로커(Redis)에 PING을 보내본다"""
    client = None
    try:
        client = redis.Redis.from_url(
            settings.CELERY_BROKER_URL,
            socket_connect_timeout=REDIS_TIMEOUT_SEC,
            socket_timeout=REDIS_TIMEOUT_SEC,
        )
        client.ping()
    except Exception as exc:
        _logger.warning("health: Redis 확인 실패 — %s: %s", type(exc).__name__, str(exc)[:200])
        return False
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass
    return True


def check_services():
    """({"status", "db", "redis"}, HTTP 상태 코드)를 돌려준다. 하나라도 실패하면 503"""
    db_ok = _check_db()
    redis_ok = _check_redis()
    all_ok = db_ok and redis_ok
    body = {
        "status": "ok" if all_ok else "fail",
        "db": "ok" if db_ok else "fail",
        "redis": "ok" if redis_ok else "fail",
    }
    return body, 200 if all_ok else 503
