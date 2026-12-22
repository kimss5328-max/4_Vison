"""
김치 이물 검사 AI 서버 (ai_service, 포트 8001) — 초안

- Django(drf/ai_gateway/services.py)만 호출한다.
- YOLO로 검출만 돌려준다. 판정(is_valid, OK/NG/UNKNOWN)과 DB 저장은 Django가 한다.
- 응답 형식: 02 데이터정의서 2-2 / API 명세서 7절 F1
- 오류 형식: README 6절 {"error": {"code", "message"}}
- 가중치 파일이 없으면 더미 모드: 기존 더미와 같은 고정 결과를 돌려준다 (팀원이 가중치 없이도 Django 흐름을 테스트할 수 있게)
- 가중치 경로는 환경변수 KIMCHI_MODEL_PATH로만 받는다. 없으면 더미 모드 (12/14 F-1)
- 응답의 mode("yolo" / "dummy")로 실제 추론인지 더미인지 구분한다 (12/14 F-2)
- 로그: 요청 헤더 X-Job-Id(= InspectionJob.id)를 받아 같은 job_id로 남긴다 (12/16 TODO 31, 규약 8-4)
  형식 `시각 레벨 fastapi event job_id=… …`, event = model_ready·model_load_failed·predict_received·
  predict_rejected·predict_dummy·predict_start(lock_wait_ms)·predict_end·predict_error. 이미지·토큰은 남기지 않는다
- 지표: GET /metrics (Prometheus 형식). AI 줄 대기, 요청 결과(status)별 건수, 모델 상태 (12/21, metrics.py, 약속 초안 5절)

실행: uvicorn main:app --port 8001   /   테스트: http://localhost:8001/docs
"""

import logging
import os
import threading
import time
from time import perf_counter

import cv2
import numpy as np
import torch
from fastapi import FastAPI, File, Header, UploadFile
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from ultralytics import YOLO

from metrics import MODEL_LOADED, REQUESTS, STAGE  # (12/21) Prometheus 지표

# 가중치 위치는 환경변수 KIMCHI_MODEL_PATH로만 받는다 (Git 제외 파일, NDA)
# 기본 경로를 두지 않는다: 옛 final_best.pt가 v4_1s 이름으로 저장되는 것을 막기 위해 (F-1, 12/14)
MODEL_PATH = os.getenv("KIMCHI_MODEL_PATH")
MODEL_KEY = "kimchi_yolo_v4_1s"  # DB AIModel.model_key와 같아야 한다
IMGSZ = 1920                  # 교과 8 학습·평가 해상도
CONF_MIN = 0.10               # 이 값 미만 검출만 버린다. 판정 기준(0.5)은 Django가 적용
CONTAIN_RATIO = 0.8           # 같은 클래스 작은 박스가 큰 박스 안에 이 비율 이상 들어가면 신뢰도 낮은 쪽 제거 (1.01이면 끔)
DEVICE = "0" if torch.cuda.is_available() else "cpu"  # GPU가 있으면 GPU

# (12/16) 로그 추가 — 규약 8-4 형식: 시각 레벨 component event key=value
# (12/17) 로그 시각을 한국 시간 + 밀리초 + "+09:00"으로 (로그구조 md 2절, worker·화면 로그와 같게)
KST_OFFSET_SEC = 9 * 60 * 60
logging.Formatter.converter = staticmethod(lambda t: time.gmtime(t + KST_OFFSET_SEC))   # 컨테이너가 UTC여도 한국 시간
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s.%(msecs)03d+09:00 %(levelname)s fastapi %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log = logging.getLogger("kimchi_ai")

app = FastAPI(title="kimchi ai_service")
lock = threading.Lock()  # YOLO 모델은 동시에 두 요청이 쓰면 안 된다

# 서버 시작 때 모델을 한 번만 불러온다. 파일이 없으면 서버는 켜지고 더미 모드로 동작한다.
model = None
load_error = None
if not MODEL_PATH:
    load_error = "KIMCHI_MODEL_PATH가 설정되지 않았습니다"
    log.warning("model_load_failed mode=dummy error=%s", load_error)  # (12/16) print → 로그
else:
    try:
        load_started = perf_counter()  # (12/16)
        model = YOLO(MODEL_PATH)
        # 첫 요청만 느린 문제 방지 (Django timeout 5초): 빈 이미지로 한 번 미리 추론
        model.predict(np.zeros((640, 640, 3), dtype=np.uint8), imgsz=IMGSZ, device=DEVICE, verbose=False)
        log.info("model_ready model_key=%s device=%s load_ms=%.0f", MODEL_KEY,
                 "GPU" if DEVICE != "cpu" else "CPU", (perf_counter() - load_started) * 1000)  # (12/16)
    except Exception as e:
        load_error = f"모델을 불러오지 못했습니다: {MODEL_PATH} ({e})"
        log.warning("model_load_failed mode=dummy error=%s", load_error)  # (12/16) print → 로그

MODEL_LOADED.set(0 if model is None else 1)  # (12/21) 1 = yolo, 0 = 더미


# 가중치가 없을 때 돌려줄 고정 결과 (이전 더미 main.py와 같은 내용, 클래스 이름만 dataset.yaml 기준)
DUMMY_DETECTIONS = [
    {"class_id": 0, "label": "나뭇잎·종이류", "confidence": 0.92, "box": [120, 340, 180, 410]},
    {"class_id": 1, "label": "플라스틱·돌·금속류", "confidence": 0.81, "box": [560, 220, 640, 300]},
    {"class_id": 5, "label": "병해·갈변", "confidence": 0.34, "box": [900, 500, 960, 540]},
]


def error(status_code, code, message):
    return JSONResponse(status_code=status_code, content={"error": {"code": code, "message": message}})


def remove_contained(detections, ratio=CONTAIN_RATIO):
    """같은 클래스에서 한 박스가 다른 박스 안에 ratio 이상 들어가면 신뢰도 높은 박스만 남긴다 (12/15 B안)
    - 겹친 묶음의 최고 신뢰도 박스는 항상 남으므로 OK/NG/UNKNOWN 판정은 바뀌지 않는다
    - 다른 클래스끼리는 비교하지 않는다"""
    kept = []
    for d in sorted(detections, key=lambda x: x["confidence"], reverse=True):  # 신뢰도 높은 순
        x1, y1, x2, y2 = d["box"]
        area_d = max(0, x2 - x1) * max(0, y2 - y1)
        drop = False
        for k in kept:
            if k["class_id"] != d["class_id"]:
                continue
            kx1, ky1, kx2, ky2 = k["box"]
            area_k = max(0, kx2 - kx1) * max(0, ky2 - ky1)
            inter = max(0, min(x2, kx2) - max(x1, kx1)) * max(0, min(y2, ky2) - max(y1, ky1))
            smaller = min(area_d, area_k)
            if smaller > 0 and inter / smaller >= ratio:  # 작은 쪽이 큰 쪽 안에 ratio 이상
                drop = True
                break
        if not drop:
            kept.append(d)
    return kept


@app.get("/health")
def health():
    """AI 서버와 모델이 준비됐는지 확인"""
    if model is None:
        return {"status": "ok", "model_key": MODEL_KEY, "mode": "dummy"}  # 가중치 없음 → 더미 결과
    return {"status": "ok", "model_key": MODEL_KEY, "mode": "yolo", "device": "GPU" if DEVICE != "cpu" else "CPU"}


@app.get("/metrics")
def metrics():
    """Prometheus가 가져가는 지표 (12/21). 검사 기능과 관계없다.
    우리 로그(fastapi event)는 남기지 않지만, uvicorn 접속 로그 "GET /metrics 200"은 수집할 때마다(5초) 한 줄씩 남는다"""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/predict")
def predict(file: UploadFile = File(...), x_job_id: str | None = Header(default=None)):
    """이미지 1장을 YOLO로 추론해 검출 결과를 돌려준다
    x_job_id: 요청 헤더 X-Job-Id (Django가 보내는 InspectionJob.id). 없으면 "-" (12/16)"""
    job_id = x_job_id or "-"      # (12/16) 로그 식별값
    started = perf_counter()      # (12/16) 요청 전체 시간
    data = file.file.read()
    log.info("predict_received job_id=%s bytes=%d", job_id, len(data))  # (12/16)
    if not data:
        log.warning("predict_rejected job_id=%s status=400 error=FILE_REQUIRED", job_id)  # (12/16)
        REQUESTS.labels("400").inc()  # (12/21) M07
        return error(400, "FILE_REQUIRED", "빈 파일입니다")
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        log.warning("predict_rejected job_id=%s status=400 error=NOT_IMAGE", job_id)  # (12/16)
        REQUESTS.labels("400").inc()  # (12/21) M07
        return error(400, "NOT_IMAGE", "이미지로 읽을 수 없는 파일입니다")
    height, width = image.shape[:2]

    if model is None:  # 더미 모드
        # (12/16) 더미 결과도 Django가 진짜처럼 저장하므로(08 #14) 로그로라도 드러나게 WARNING
        log.warning("predict_dummy job_id=%s status=200", job_id)
        REQUESTS.labels("200").inc()  # (12/21) M07 (더미인지는 kimchi_ai_model_loaded로 본다)
        return {"status": "ok", "model_key": MODEL_KEY, "mode": "dummy",
                "image_size": {"width": width, "height": height},
                "detections": DUMMY_DETECTIONS, "inference_ms": 14.0}

    try:
        waited = perf_counter()  # (12/16) lock 대기 시간 — 동시 요청이 몰리면 여기서 줄을 선다
        with lock:
            lock_wait = perf_counter() - waited  # (12/21) 로그와 지표가 같은 값을 쓰게 한 번만 잰다
            log.info("predict_start job_id=%s lock_wait_ms=%.1f", job_id, lock_wait * 1000)
            STAGE.labels("lock_wait").observe(lock_wait)  # (12/21) M06 AI 줄 대기
            result = model.predict(image, imgsz=IMGSZ, conf=CONF_MIN, device=DEVICE, verbose=False)[0]
    except Exception:  # GPU 메모리 부족 등: 기본 500(글자) 대신 같은 오류 형식으로 (12/14)
        log.exception("predict_error job_id=%s status=500 error=INFERENCE_FAILED", job_id)  # (12/16) 원인까지
        REQUESTS.labels("500").inc()  # (12/21) M07
        return error(500, "INFERENCE_FAILED", "AI 추론 중 오류가 났습니다")

    detections = []
    for xyxy, cls, conf in zip(result.boxes.xyxy.tolist(), result.boxes.cls.tolist(), result.boxes.conf.tolist()):
        class_id = int(cls)
        detections.append({
            "class_id": class_id,
            "label": model.names[class_id],          # dataset.yaml의 클래스 이름
            "confidence": round(conf, 4),
            "box": [round(v) for v in xyxy],         # 원본 이미지 px [x1, y1, x2, y2]
        })

    detections = remove_contained(detections)  # 같은 자리 중복 박스 정리 (12/15)

    inference_ms = round(result.speed["inference"], 1)
    log.info("predict_end job_id=%s detections=%d inference_ms=%.1f duration_ms=%.1f status=200",
             job_id, len(detections), inference_ms, (perf_counter() - started) * 1000)  # (12/16)
    REQUESTS.labels("200").inc()  # (12/21) M07. 추론 시간은 worker가 stage="inference"로 기록
    return {
        "status": "ok",
        "model_key": MODEL_KEY,
        "mode": "yolo",
        "image_size": {"width": width, "height": height},
        "detections": detections,
        "inference_ms": inference_ms,  # 모델 추론 시간만 (KPI 평균 추론 시간)
    }