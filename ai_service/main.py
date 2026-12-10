"""
김치 이물 검사 AI 서버 (ai_service, 포트 8001) — 초안

- Django(drf/ai_gateway/services.py)만 호출한다.
- YOLO로 검출만 돌려준다. 판정(is_valid, OK/NG/UNKNOWN)과 DB 저장은 Django가 한다.
- 응답 형식: 02 데이터정의서 2-2 / API 명세서 7절 F1
- 오류 형식: README 6절 {"error": {"code", "message"}}
- 가중치 파일이 없으면 더미 모드: 기존 더미와 같은 고정 결과를 돌려준다 (팀원이 가중치 없이도 Django 흐름을 테스트할 수 있게)

실행: uvicorn main:app --port 8001   /   테스트: http://localhost:8001/docs
"""

import hashlib
import os
import threading
from pathlib import Path

import cv2
import numpy as np
import torch
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import JSONResponse
from ultralytics import YOLO

# 가중치 위치: model/subject8_kimchi_detection/models/final/final_best.pt (Git 제외 파일)
REPO_ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = Path(os.getenv(
    "KIMCHI_MODEL_PATH",
    REPO_ROOT / "model" / "subject8_kimchi_detection" / "models" / "final" / "final_best.pt",
))
MODEL_KEY = "kimchi_yolo_v4_1s"  # DB AIModel.model_key와 같아야 한다
# 위 MODEL_KEY에 해당하는 가중치의 sha256 (handoff sha256.txt). 다른 파일이면 쓰지 않는다
MODEL_SHA256 = "1f26132663c0fcc723f85a8b2783e3fca22a6cd2d84a6b505fd11cdd2f28145b"
DUMMY_KEY = "kimchi_dummy"     # 더미 결과용 이름. DB에 없으므로 Django가 저장하지 않는다 (502)
IMGSZ = 1920                  # 교과 8 학습·평가 해상도
CONF_MIN = 0.10               # 이 값 미만 검출만 버린다. 판정 기준(0.5)은 Django가 적용
DEVICE = "0" if torch.cuda.is_available() else "cpu"  # GPU가 있으면 GPU

app = FastAPI(title="kimchi ai_service")
lock = threading.Lock()  # YOLO 모델은 동시에 두 요청이 쓰면 안 된다

def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


# 서버 시작 때 모델을 한 번만 불러온다. 파일이 없거나 sha256이 다르면 서버는 켜지고 더미 모드로 동작한다.
model = None
load_error = None
try:
    actual = sha256_of(MODEL_PATH)               # 파일이 없으면 여기서 FileNotFoundError
    if actual != MODEL_SHA256:
        raise ValueError(f"가중치가 {MODEL_KEY}가 아님 (sha256 {actual[:12]}, 기대 {MODEL_SHA256[:12]})")
    model = YOLO(str(MODEL_PATH))
    # 첫 요청만 느린 문제 방지 (Django timeout 5초): 빈 이미지로 한 번 미리 추론
    model.predict(np.zeros((640, 640, 3), dtype=np.uint8), imgsz=IMGSZ, device=DEVICE, verbose=False)
    print(f"모델 로드 완료: {MODEL_PATH} / 장치: {'GPU' if DEVICE != 'cpu' else 'CPU'}")
except Exception as e:
    load_error = f"모델을 불러오지 못했습니다: {MODEL_PATH} ({e})"
    print(load_error, "→ 더미 모드로 실행합니다")


# 가중치가 없을 때 돌려줄 고정 결과 (이전 더미 main.py와 같은 내용, 클래스 이름만 dataset.yaml 기준)
DUMMY_DETECTIONS = [
    {"class_id": 0, "label": "나뭇잎·종이류", "confidence": 0.92, "box": [120, 340, 180, 410]},
    {"class_id": 1, "label": "플라스틱·돌·금속류", "confidence": 0.81, "box": [560, 220, 640, 300]},
    {"class_id": 5, "label": "병해·갈변", "confidence": 0.34, "box": [900, 500, 960, 540]},
]


def error(status_code, code, message):
    return JSONResponse(status_code=status_code, content={"error": {"code": code, "message": message}})


@app.get("/health")
def health():
    """AI 서버와 모델이 준비됐는지 확인"""
    if model is None:
        return {"status": "ok", "model_key": DUMMY_KEY, "mode": "dummy"}  # 가중치 없음·sha 다름 → 더미 결과
    return {"status": "ok", "model_key": MODEL_KEY, "mode": "yolo", "device": "GPU" if DEVICE != "cpu" else "CPU"}


@app.post("/predict")
def predict(file: UploadFile = File(...)):
    """이미지 1장을 YOLO로 추론해 검출 결과를 돌려준다"""
    data = file.file.read()
    if not data:
        return error(400, "FILE_REQUIRED", "빈 파일입니다")
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        return error(400, "NOT_IMAGE", "이미지로 읽을 수 없는 파일입니다")
    height, width = image.shape[:2]

    if model is None:  # 더미 모드
        return {"status": "ok", "model_key": DUMMY_KEY, "image_size": {"width": width, "height": height},
                "detections": DUMMY_DETECTIONS, "inference_ms": 14.0}

    with lock:
        result = model.predict(image, imgsz=IMGSZ, conf=CONF_MIN, device=DEVICE, verbose=False)[0]

    detections = []
    for xyxy, cls, conf in zip(result.boxes.xyxy.tolist(), result.boxes.cls.tolist(), result.boxes.conf.tolist()):
        class_id = int(cls)
        detections.append({
            "class_id": class_id,
            "label": model.names[class_id],          # dataset.yaml의 클래스 이름
            "confidence": round(conf, 4),
            "box": [round(v) for v in xyxy],         # 원본 이미지 px [x1, y1, x2, y2]
        })

    return {
        "status": "ok",
        "model_key": MODEL_KEY,
        "image_size": {"width": width, "height": height},
        "detections": detections,
        "inference_ms": round(result.speed["inference"], 1),  # 모델 추론 시간만 (KPI 평균 추론 시간)
    }