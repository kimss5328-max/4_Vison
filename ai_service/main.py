from fastapi import FastAPI, File, HTTPException, UploadFile

app = FastAPI(title="kimchi ai_service (dummy)")

# 지금 서비스 중인 모델 키 (02 문서 2-2 출력의 model_key)
MODEL_KEY = "kimchi_yolo_v1"


@app.get("/health")
def health():
    """AI 서버가 켜져 있는지 확인"""
    return {"status": "ok", "model_key": MODEL_KEY}


@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    """이미지 1장을 받아 추론 결과를 돌려줌 (지금은 모델 없는 더미)"""
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="빈 파일입니다")

    # 02 문서 2-2 출력 예시를 그대로 돌려줌 — 실제 YOLO 연결 시 이 부분만 교체
    return {
        "status": "ok",
        "model_key": MODEL_KEY,
        "image_size": {"width": 1920, "height": 1080},
        "detections": [
            {"class_id": 0, "label": "나뭇잎", "confidence": 0.92, "box": [120, 340, 180, 410]},
            {"class_id": 1, "label": "플라스틱", "confidence": 0.81, "box": [560, 220, 640, 300]},
            {"class_id": 2, "label": "갈변", "confidence": 0.34, "box": [900, 500, 960, 540]},
        ],
        "inference_ms": 14.0,
    }