import sys
import warnings

from django.apps import AppConfig


class KimchiConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'kimchi'

    def ready(self):
        """서버를 켤 때, 꺼져 있던 동안 PENDING으로 남은 검사 요청을 FAILED로 정리한다 (리뷰 3-1)

        runserver로 켤 때만 실행한다. migrate·test·shell 같은 다른 명령에서는 건너뛴다.
        """
        if "runserver" not in sys.argv:
            return
        from django.db import DatabaseError

        from .models import InspectionJob

        try:
            with warnings.catch_warnings():
                # Django는 서버 시작 중 DB 사용을 권장하지 않아 경고를 낸다. 여기서는 알고 쓰는 것이라 끈다
                warnings.simplefilter("ignore", RuntimeWarning)
                count = InspectionJob.fail_stale(minutes=0)
        except DatabaseError:        # 아직 migrate 전이라 표가 없을 때
            return
        if count:
            print(f"[kimchi] 서버 시작: 남아 있던 PENDING {count}건을 FAILED로 바꿨습니다")