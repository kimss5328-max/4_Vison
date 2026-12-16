import sys
import warnings

from django.apps import AppConfig


class KimchiConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'kimchi'

    def ready(self):
        """서버를 켤 때, 오래된 PENDING·RUNNING 검사 요청을 FAILED로 정리한다 (리뷰 3-1, 12/16 개정)

        runserver로 켤 때만 실행한다. migrate·test·shell 같은 다른 명령에서는 건너뛴다.

        12/16: 비동기 전환으로 PENDING이 "큐에서 대기 중"이 되어, 예전처럼 minutes=0으로
        부르면 아직 처리되지 않은 정상 요청까지 FAILED가 된다. runserver는 코드를 고칠 때마다
        자동 재시작하므로 개발 중에 더 자주 일어난다. 그래서 기본 기준(10분)을 쓴다.
        """
        if "runserver" not in sys.argv:
            return
        from django.db import DatabaseError

        from .models import InspectionJob

        try:
            with warnings.catch_warnings():
                # Django는 서버 시작 중 DB 사용을 권장하지 않아 경고를 낸다. 여기서는 알고 쓰는 것이라 끈다
                warnings.simplefilter("ignore", RuntimeWarning)
                count = InspectionJob.fail_stale()      # settings.INSPECT_STALE_MINUTES (기본 10분)
        except DatabaseError:        # 아직 migrate 전이라 표가 없을 때
            return
        if count:
            print(f"[kimchi] 서버 시작: 오래된 PENDING·RUNNING {count}건을 FAILED로 바꿨습니다")