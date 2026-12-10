# 과부하 테스트 2: 통계 API(/dashboard/stats/)를 동시에 여러 번 호출한다
#
#   1) 다른 터미널에서 서버를 켠다:  python manage.py runserver
#   2) 실행:  python load_requests.py
#      옵션:  python load_requests.py --url http://127.0.0.1:8000 --levels 1,5,20,50 --requests 100 --days 7
#
# - 본인 PC의 개발 서버(127.0.0.1, localhost)에만 보낸다. 다른 주소는 거부한다.
# - 로그인은 비밀번호 없이 한다: 관리자 계정의 세션을 DB에 직접 만들고, 끝나면 지운다.
# - 결과: 동시 요청 수마다 성공·실패 수, 응답 시간(중간값, 95%, 최대), 초당 처리 건수

import argparse
import os
import statistics
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from urllib.parse import urlparse

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY  # noqa: E402
from django.contrib.sessions.backends.db import SessionStore  # noqa: E402
from django.contrib.sessions.models import Session  # noqa: E402
from django.db import OperationalError  # noqa: E402

from kimchi.models import User  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8000")
parser.add_argument("--levels", default="1,5,20,50", help="동시 요청 수 (쉼표로 구분)")
parser.add_argument("--requests", type=int, default=100, help="단계마다 보낼 전체 요청 수")
parser.add_argument("--days", type=int, default=7, help="조회 기간 (일)")
args = parser.parse_args()

host = urlparse(args.url).hostname
if host not in ("127.0.0.1", "localhost", "::1"):
    sys.exit("본인 PC의 개발 서버(127.0.0.1, localhost)에만 실행할 수 있습니다.")

director = User.objects.filter(is_director=True).order_by("id").first()
if director is None:
    sys.exit("관리자 계정이 없습니다. python manage.py createsuperuser 로 먼저 만드세요.")

def with_retry(action, tries=20):
    """SQLite가 잠겨 있으면(database is locked) 잠깐 기다렸다가 다시 한다."""
    for attempt in range(tries):
        try:
            return action()
        except OperationalError:
            if attempt == tries - 1:
                raise
            time.sleep(1)


# 관리자 로그인 세션을 직접 만든다 (비밀번호를 쓰지 않는다)
session = SessionStore()
session[SESSION_KEY] = str(director.pk)
session[BACKEND_SESSION_KEY] = settings.AUTHENTICATION_BACKENDS[0]
session[HASH_SESSION_KEY] = director.get_session_auth_hash()
with_retry(session.create)
session_key = session.session_key

end = date.today()
start = end - timedelta(days=args.days - 1)
target = f"{args.url.rstrip('/')}/dashboard/stats/?start={start}&end={end}"
headers = {"Cookie": f"{settings.SESSION_COOKIE_NAME}={session_key}", "Accept": "application/json"}


def call(_):
    began = time.perf_counter()
    try:
        with urllib.request.urlopen(urllib.request.Request(target, headers=headers), timeout=60) as res:
            res.read()
            status = res.status
    except urllib.error.HTTPError as e:
        status = e.code
    except Exception as e:          # 연결 거부, 시간 초과 등
        status = type(e).__name__
    return status, (time.perf_counter() - began) * 1000


print(f"대상: {target}")
print(f"관리자: {director.username} / 단계마다 {args.requests}건")
print(f"{'동시':>4} {'성공':>5} {'실패':>5} {'중간값':>9} {'95%':>9} {'최대':>9} {'초당':>7}  실패 내용")
try:
    for level in [int(x) for x in args.levels.split(",")]:
        began = time.perf_counter()
        with ThreadPoolExecutor(max_workers=level) as pool:
            results = list(pool.map(call, range(args.requests)))
        elapsed = time.perf_counter() - began

        times = sorted(ms for _, ms in results)
        ok = sum(1 for status, _ in results if status == 200)
        failures = {}
        for status, _ in results:
            if status != 200:
                failures[status] = failures.get(status, 0) + 1
        p95 = times[max(0, int(len(times) * 0.95) - 1)]
        print(f"{level:>4} {ok:>5} {len(results) - ok:>5} {statistics.median(times):>7.0f}ms {p95:>7.0f}ms "
              f"{times[-1]:>7.0f}ms {len(results) / elapsed:>6.1f}  {failures or ''}")
finally:
    # 테스트용 세션을 지운다 (서버가 밀린 요청을 처리하는 중이면 잠깐 기다린다)
    with_retry(lambda: Session.objects.filter(session_key=session_key).delete())
