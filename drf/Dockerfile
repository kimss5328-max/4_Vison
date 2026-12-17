# drf — Django + Celery worker 공용 이미지 (11회차 Docker, 12/16)
#
# compose의 django 서비스와 worker 서비스가 이 이미지 하나를 같이 쓴다.
# 빌드는 한 번, 실행 명령만 compose에서 다르게 준다.
#   django : python manage.py runserver 0.0.0.0:8000  (이 파일의 CMD)
#   worker : celery -A config worker -l info          (compose에서 덮어씀)
FROM python:3.11-slim

# PYTHONDONTWRITEBYTECODE: .pyc를 만들지 않는다 (이미지 용량·권한 문제 방지)
# PYTHONUNBUFFERED: 로그를 버퍼에 가두지 않는다.
#   없으면 kimchi.tasks 로그가 docker logs에 바로 안 보인다 (12/16 로그 추가분)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# 의존성을 소스보다 먼저 설치한다.
# 이렇게 해야 코드만 고쳤을 때 이 층이 캐시에서 재사용되어 재설치를 건너뛴다.
# psycopg2-binary·pandas·pyarrow·numpy 모두 wheel이라 컴파일이 없다 (시스템 패키지 불필요).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# 과제 ③ 지정. 0.0.0.0이어야 호스트 브라우저에서 접속된다.
# 127.0.0.1로 띄우면 컨테이너 안에서만 열려 localhost:8000이 안 열린다.
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

