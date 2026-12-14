# 조각김치 이물검출 검사 서비스

학습한 이물검출 모델을 웹 서비스로 연결하는 저장소입니다.
Django(DRF)가 요청을 받아 AI 서버(FastAPI)를 호출하고, 결과를 돌려줍니다.

> 교과 7 라벨링 프로그램(`subject7_kimchi_labeling/`)은 이 브랜치에서 제외했습니다. 필요하면 `main` 브랜치에서 확인하세요.

---

## 1. 폴더 구조

```text
4_Vison/
├─ model/
│  └─ subject8_kimchi_detection/   YOLO 학습·평가 코드 (교과 8)
├─ drf/                            Django + DRF 서버 (포트 8000)
│  ├─ config/                      설정(settings.py)·주소(urls.py)
│  ├─ kimchi/                      사용자(User) 등 검사 데이터
│  └─ ai_gateway/                  AI 서버 호출 담당
└─ ai_service/                     FastAPI AI 서버 (포트 8001, 지금은 더미 응답)
```

## 2. 요청 흐름

```text
클라이언트(Postman·curl, 이후 브라우저)
  → drf/config/urls.py → ai_gateway/urls.py → views.py → services.py
  → ai_service/main.py (/predict) → JSON 응답
```

---

## 3. 처음 세팅 (WSL Ubuntu, Python 3.10 기준)

### 3-1. uv 설치 (한 번만)

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
uv --version
```

### 3-2. Django 서버 세팅

```bash
cd drf
uv venv
source .venv/bin/activate
uv pip install -r requirements.txt
cp .env.example .env
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

출력된 키를 `drf/.env`의 `SECRET_KEY='...'` 따옴표 안에 붙여 넣은 뒤:

```bash
python manage.py migrate
```

### 3-3. AI 서버 세팅

```bash
cd ai_service
uv venv
source .venv/bin/activate
uv pip install -r requirements.txt
```

---

## 4. 실행 (터미널 2개)

| 터미널 | 위치 | 명령 |
|---|---|---|
| 1 | `ai_service/` | `source .venv/bin/activate` → `uvicorn main:app --port 8001 --reload` |
| 2 | `drf/` | `source .venv/bin/activate` → `python manage.py runserver 8000` |

서버를 켠 터미널은 닫지 마세요. 닫으면 서버도 꺼집니다.

## 5. 동작 확인 (터미널 3)

```bash
curl http://127.0.0.1:8000/api/ai/health/
echo test > /tmp/test.jpg
curl -F "file=@/tmp/test.jpg" http://127.0.0.1:8000/api/ai/predict/
```

| 확인 | 기대 결과 |
|---|---|
| health | 200 `{"status":"ok","model_key":"kimchi_yolo_v4_1s","mode":"dummy"}` (가중치 있으면 `"mode":"yolo"`) |
| predict + 파일 | 200, `detections` 3개 (더미) |
| predict, 파일 없음 | 400 `FILE_REQUIRED` |
| AI 서버를 끄고 health | 503 `AI_SERVER_DOWN` |

---

## 6. API 목록

| 메서드 | 주소 | 설명 |
|---|---|---|
| GET | `/api/ai/health/` | AI 서버 연결 확인 |
| POST | `/api/ai/predict/` | form-data `file`에 이미지 1장 → 추론 결과 JSON |

오류 응답 형식 (모든 API 공통):

```json
{"error": {"code": "AI_SERVER_DOWN", "message": "AI 서버에 연결할 수 없습니다"}}
```

| code | HTTP | 상황 |
|---|---|---|
| FILE_REQUIRED | 400 | 요청에 file 없음 |
| AI_BAD_RESPONSE | 502 | AI 서버 오류 응답 또는 JSON 아님 |
| AI_SERVER_DOWN | 503 | AI 서버에 연결 안 됨 |
| AI_TIMEOUT | 504 | AI 서버가 5초 안에 응답 없음 |

---

## 7. 교과 8 — YOLO 학습·평가

```bash
cd model/subject8_kimchi_detection
pip install -r requirements.txt
python scripts/03_build_split.py --include all --counts 600 100 100 100
mkdir -p runs
python -u scripts/06_train_baseline.py 2>&1 | tee runs/baseline_v1.log
yolo val model=models/final/final_best.pt data=configs/dataset.yaml split=val imgsz=1920 batch=3
```

상세: [`model/subject8_kimchi_detection/README.md`](model/subject8_kimchi_detection/README.md)

---

## 8. 데이터 보안 및 NDA 지침

* 기업 제공 원본 데이터셋(`.jpg`, `.png`, `.txt`), 학습 가중치(`.pt`), 시각화 결과물은 보안 및 NDA 규정에 따라 Git 추적에서 제외됩니다.
* `.env`(비밀 키), `db.sqlite3`, `.venv/`도 Git에 올리지 않습니다. 팀원은 `.env.example`을 복사해 각자 만듭니다.

## 9. 시연 동영상

https://www.youtube.com/watch?v=P24SH9Q0_8k
