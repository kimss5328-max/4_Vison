# ai_service — FastAPI + YOLO 추론 서버 이미지 (12/28: PyTorch → ONNX Runtime)
#
# 모델 파일(.onnx)은 이미지에 넣지 않는다 (NDA, Git 제외).
# 실행할 때 볼륨(:ro)으로 연결하고 KIMCHI_MODEL_PATH로 위치를 알려 준다.
# KIMCHI_MODEL_PATH가 없거나 틀리면 에러 없이 더미 모드로 뜬다 → /health의 mode로 확인
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# opencv-python-headless는 화면 기능이 없는 판이라 libGL 같은 시스템 라이브러리가 필요 없다.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# main.py가 import하는 파일이 빠지면 서버가 안 뜬다
COPY main.py metrics.py detector.py ./

EXPOSE 8001

# 과제 ② 지정. 0.0.0.0이어야 호스트와 다른 컨테이너(django·worker)에서 접속된다.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]