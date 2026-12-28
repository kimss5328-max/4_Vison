# ai_service — FastAPI + YOLO 추론 서버 이미지 (11회차 Docker ②, 12/16)
#
# 모델 가중치(.pt)는 이미지에 넣지 않는다 (NDA, Git 제외).
# 실행할 때 볼륨(:ro)으로 연결하고 KIMCHI_MODEL_PATH로 위치를 알려 준다.
# KIMCHI_MODEL_PATH가 없거나 틀리면 에러 없이 더미 모드로 뜬다 → /health의 mode로 확인
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# opencv-python은 slim 이미지에 없는 libGL·glib가 있어야 import된다.
# requirements.txt(모델 팀과 버전을 맞춘 파일)를 고치지 않으려고 시스템 라이브러리를 깐다.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .

# torch·torchvision을 CPU 판으로 먼저 깐다.
# PyPI 기본판은 CUDA 묶음(nvidia-* 수 GB)을 같이 받는데, 컨테이너는 GPU 설정이 없어 어차피 CPU로 돈다.
# 다음 줄 requirements.txt의 torch==2.14.1은 2.14.1+cpu로 충족되어 다시 받지 않는다.
RUN pip install --no-cache-dir torch==2.14.1 torchvision==0.29.1 \
      --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir -r requirements.txt

# (12/21) metrics.py 추가 — 빠지면 main.py의 import에서 오류가 나 서버가 안 뜬다
COPY main.py metrics.py ./

EXPOSE 8001

# 과제 ② 지정. 0.0.0.0이어야 호스트와 다른 컨테이너(django·worker)에서 접속된다.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]

# 자동 배포 확인용 버전 표시
LABEL edu.vision14.revision="cd-test-01"

# 자동 배포 확인용 버전 표시
LABEL edu.vision14.revision="cd-test-01"
