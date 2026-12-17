"""
Celery 앱 설정 (12/16 10회차 비동기 검사)

브로커는 Redis. 결과 저장소(result backend)는 쓰지 않는다.
검사 상태와 결과는 PostgreSQL의 InspectionJob·InferenceEvent에서 읽는다 (12/16 결정).
worker 실행: celery -A config worker -l info
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("kimchi")

# settings.py의 CELERY_로 시작하는 설정을 가져온다 (CELERY_BROKER_URL → broker_url)
app.config_from_object("django.conf:settings", namespace="CELERY")

# 각 앱의 tasks.py를 찾는다 (kimchi/tasks.py)
app.autodiscover_tasks()