# ai_service — 김치 이물 검사 AI 서버 (FastAPI)

Django(`drf/ai_gateway/services.py`)가 이미지 1장을 보내면 YOLO로 이물을 검출해 JSON으로 돌려준다.
**판정(OK / NG / UNKNOWN)과 DB 저장은 Django가 한다.** 이 서버는 검출만 한다. 브라우저는 이 서버를 직접 부르지 않는다.

```text
브라우저 → Django(8000) → ai_gateway/services.py → ai_service(8001) /predict → YOLO
```

## 1. 검증된 환경 (2026-12-08, 김주한 PC에서 확인)

| 항목 | 버전 |
| --- | --- |
| OS | Windows 11 + WSL2 Ubuntu |
| Python | 3.14.7 |
| PyTorch | 2.14.1+cu130 (`torch.cuda.is_available()` = True) |
| Ultralytics | 8.4.175 |
| OpenCV | 5.0.0.93 |
| FastAPI / uvicorn | 0.162.5 / 0.54.0 |
| GPU | NVIDIA GeForce RTX 3060 12GB, 드라이버 610.88 |

- 패키지 버전은 `requirements.txt`에 고정되어 있다.
- 저장소 README 3절의 기준은 Python 3.10이다. 3.14.7에서도 설치와 GPU 인식은 확인했다. 3.10에서는 아직 확인하지 않았다.

## 2. 설치 (WSL에서)

**PowerShell이 아니라 WSL**에서 실행한다. 프롬프트가 `PS C:\`로 시작하면 PowerShell이니 `wsl`을 입력해 들어간다.

```bash
cd ~/4_Vison/ai_service
uv venv                                   # uv가 없으면: pip install uv
source .venv/bin/activate
uv pip install -r requirements.txt        # torch(GPU용)가 커서 시간이 걸린다

# GPU 확인: 2.14.1+cu130 True 가 나오면 정상
python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

- `False`가 나오면 Windows에서 `nvidia-smi`를 실행해 드라이버를 확인한다. WSL 안에는 드라이버를 설치하지 않는다.

## 3. 모델(가중치) 준비

| 항목 | 값 |
| --- | --- |
| 서비스 모델 | `kimchi_yolo_v4_1s.pt` (`baseline_v4_1s`, YOLO11n, imgsz 1920, 타일 없음, 김도은 12/9 전달) |
| 확인값 | 받은 폴더에서 `sha256sum -c sha256.txt` → `OK` (`1f26132663c0`로 시작) |
| 학습 환경 | Python 3.10.12 / PyTorch 2.14.1+cu130 / Ultralytics 8.4.190. 이 서버의 8.4.175에서도 로드·추론 확인 |
| 받는 법 | GitHub에 없다 (`.gitignore`의 `*.pt`, NDA). 모델 담당에게 USB나 공유 드라이브로 받는다 |

가중치 경로는 **환경변수 `KIMCHI_MODEL_PATH`로만** 지정한다 (12/14 F-1). 코드 안에 기본 경로는 없다. 지정하지 않으면 서버는 켜지지만 **더미 모드**가 된다 (4절).

```bash
# 받은 위치를 그대로 지정
M=/mnt/c/Users/<사용자>/Downloads/<압축 푼 폴더>/handoff_v4_1s/kimchi_yolo_v4_1s.pt
sha256sum $M                                   # 1f26132663c0로 시작하는지 확인
KIMCHI_MODEL_PATH=$M uvicorn main:app --port 8001
```

- ~~방법 2: 코드 기본 경로(`models/final/final_best.pt`)에 복사~~ → 12/14부터 없음. 예전 `final_best.pt`가 v4_1s 이름으로 저장되는 것을 막기 위해 기본 경로를 지웠다.

- 방법 2는 파일 이름만 보고 어떤 모델인지 알 수 없으므로, 서버 로그의 경로와 `sha256sum`으로 확인한다.

## 4. 실행

```bash
cd ~/4_Vison/ai_service
source .venv/bin/activate
KIMCHI_MODEL_PATH=$M uvicorn main:app --port 8001   # 127.0.0.1:8001 (외부에 열지 않음). $M은 3절
```

| 확인 | 주소 | 기대 결과 |
| --- | --- | --- |
| 서버 상태 | http://localhost:8001/health | `{"status":"ok","model_key":"kimchi_yolo_v4_1s","mode":"yolo","device":"GPU"}` |
| API 테스트 | http://localhost:8001/docs | `POST /predict` → Try it out → 이미지 선택 → Execute |

### 동작 모드

| mode | 조건 | 동작 |
| --- | --- | --- |
| `yolo` | 가중치 파일이 있음 | 실제 YOLO 추론. 서버 시작 때 모델을 한 번 불러오고 워밍업 추론을 한다 |
| `dummy` | `KIMCHI_MODEL_PATH`가 없거나 가중치를 읽지 못함 | 고정 결과 3개를 돌려준다. 가중치 없이도 Django 흐름을 테스트할 수 있다 |

> ⚠ 더미 결과도 `model_key`가 `kimchi_yolo_v4_1s`로 나가서, Django가 **진짜 결과처럼 DB에 저장**한다 (Django는 `mode`를 보지 않음, 08 체크리스트 #14 [미정]). 12/14 재현: 환경변수 없이 켜고 검사 → 201 NG, 검출 3개가 저장됨. **시연·점검 전에 `/health`가 `"mode": "yolo"`인지 먼저 확인한다.**

서버를 켤 때 터미널에 둘 중 하나가 나온다.

```text
모델 로드 완료: .../kimchi_yolo_v4_1s.pt / 장치: GPU     ← yolo 모드
모델을 불러오지 못했습니다: ... → 더미 모드로 실행합니다    ← dummy 모드
```

## 5. 추론 설정

| 설정 | 값 | 설명 |
| --- | --- | --- |
| `IMGSZ` | 1920 | 교과 8 학습·평가 해상도와 같음 |
| `CONF_MIN` | 0.10 | 이 값 미만 검출만 버린다. **판정 기준(threshold)이 아니다.** 판정은 Django가 한다 |
| IoU (NMS) | 0.7 | Ultralytics 기본값 |
| `CONTAIN_RATIO` | 0.8 | 같은 클래스에서 작은 박스가 큰 박스 안에 이 비율 이상 들어가면 신뢰도 낮은 쪽을 버린다(같은 자리 중복 박스 정리, 12/15). `1.01`이면 끔. 겹친 묶음의 최고 신뢰도 박스는 남으므로 판정은 안 바뀜 |
| 장치 | 자동 | GPU가 있으면 GPU(cuda:0), 없으면 CPU |
| `MODEL_KEY` | `kimchi_yolo_v4_1s` | DB `AIModel.model_key`와 같아야 한다. 모델을 바꾸면 둘 다 같이 바꾼다 |

- 원본 4848×2704 1장 기준 (12/9, v4_1s, warm-up 제외 10회 평균): 추론(`inference_ms`) GPU RTX 3060 약 13 ms / CPU 약 113 ms, `/predict` 전체 GPU 약 97 ms / CPU 약 205 ms. **GPU로 실행한다.**
- 요청이 10초 이상 없으면 GPU가 절전(P8)으로 내려가 그 뒤 첫 요청만 약 220~265 ms 걸린다. 다음 요청부터 13 ms대. timeout(5초)에는 영향 없음.
- 클래스 0~6 이름은 가중치 안의 names를 그대로 쓴다 (`model/subject8_kimchi_detection/configs/dataset.yaml`과 같음).

## 6. API 요약

자세한 내용은 `08_API명세서.md`의 AI-01·AI-02에 있다.

| ID | 메서드·경로 | 요청 | 성공 응답 |
| --- | --- | --- | --- |
| AI-01 | `POST /predict` | form-data `file` (이미지 1장) | `status`, `model_key`, `mode`, `image_size`, `detections[]`, `inference_ms` |
| AI-02 | `GET /health` | 없음 | `status`, `model_key`, `mode`, (`yolo`일 때) `device` |
| AI-03 | `GET /metrics` | 없음 | Prometheus 형식 텍스트 (아래 "지표", 12/21) |

오류는 `{"error": {"code", "message"}}` 형식이다. Django를 거치면 아래처럼 바뀐다 (`drf/ai_gateway/services.py`).

| 상황 | AI 서버 응답 | Django 응답 (화면·장치가 받는 것) |
| --- | --- | --- |
| 이미지로 읽을 수 없음 | 400 `NOT_IMAGE` | 502 `AI_BAD_RESPONSE` "AI 서버 오류 응답 (HTTP 400 NOT_IMAGE)" |
| 추론 중 예외 (GPU 메모리 부족 등) | 500 `INFERENCE_FAILED` | 502 `AI_BAD_RESPONSE` "AI 서버 오류 응답 (HTTP 500 INFERENCE_FAILED)" |
| AI 서버가 꺼져 있음 | — | 503 `AI_SERVER_DOWN` |
| `/predict`가 5초 안에 응답 없음 | — | 504 `AI_TIMEOUT` "5초 안에…" |
| `/health`가 2초 안에 응답 없음 | — | 504 `AI_TIMEOUT` "2초 안에…" (관리자 통계가 오래 멈추지 않게, 12/14 A-1) |
| 그 밖의 요청 오류 (잘못된 주소 등) | — | 502 `AI_BAD_RESPONSE` "AI 서버 요청에 실패했습니다" |
| Django를 로그인 없이 부름 (`/api/ai/*`) | — | 401 `LOGIN_REQUIRED` |

### 지표 (Prometheus, 12/21)

Prometheus가 `fastapi:8001/metrics`를 5초마다 가져간다 (job `fastapi`). 정의는 `metrics.py`, 이름은 팀 모니터링 약속 초안 5절 기준.

| 지표 | 종류 | 뜻 | 기록 위치 (로그) |
| --- | --- | --- | --- |
| `kimchi_ai_stage_duration_seconds{stage="lock_wait"}` | Histogram | M06 AI 줄 대기(초). 한 번에 한 장만 추론하므로 몰리면 커진다 | `predict_start` (`lock_wait_ms`) |
| `kimchi_ai_requests_total{status="200"/"400"/"500"}` | Counter | M07 요청 결과별 건수 | `predict_end`·`predict_dummy` / `predict_rejected` / `predict_error` |
| `kimchi_ai_model_loaded` | Gauge | 1 = yolo, 0 = 더미. 더미도 200이라 status로는 구분이 안 된다 | 서버 시작 |

- 추론 시간(`inference`)·AI 왕복(`ai_http`)은 worker가 기록한다. AI 서버가 꺼진 것은 `up{job="fastapi"}`(Prometheus가 자동으로 만듦)로 본다.
- 확인: `curl -s http://127.0.0.1:8001/metrics | grep ^kimchi_ai`
- 수집할 때마다 uvicorn 접속 로그 `GET /metrics 200`이 한 줄씩 남는다 (job_id로 찾는 데는 영향 없음).
- 코드를 바꾸면 `docker compose up -d --build fastapi`로 다시 빌드해야 반영된다 (`Dockerfile`이 `main.py`·`metrics.py`를 복사).

## 7. 문제 해결

| 증상 | 원인 | 조치 |
| --- | --- | --- |
| `address already in use` (8001) | 다른 프로그램이 8001 사용 | `docker ps`로 8001을 쓰는 컨테이너를 찾아 `docker stop 이름`. 컨테이너가 아니면 `sudo ss -ltnp \| grep 8001` |
| `'&&' 토큰은 ... 올바른 문 구분 기호가 아닙니다`, `source`를 찾을 수 없음 | PowerShell에서 실행함 | `wsl` 입력 후 다시 실행 |
| `torch.cuda.is_available()` = False | GPU 드라이버 또는 CPU용 torch | Windows에서 `nvidia-smi` 확인, `torch.__version__`에 `+cpu`가 있는지 확인 |
| `/health`의 `mode`가 `dummy` | `KIMCHI_MODEL_PATH`를 안 넣었거나 가중치를 못 읽음 | 서버 로그의 경로 확인 → `KIMCHI_MODEL_PATH` 지정 후 재시작 (3절) |
| 검사 결과가 매번 같은 3개 | 더미 모드 (위와 같음). 이 결과도 DB에 저장된다 | AI 서버 재시작 후, 더미로 저장된 기록은 팀에 알림 |
| Django 검사 시 502 "(HTTP 500 INFERENCE_FAILED)" | 추론 중 예외 (GPU 메모리 부족 등) | AI 서버 터미널의 `추론 실패:` 줄 확인 → `nvidia-smi`로 다른 프로그램이 GPU를 쓰는지 확인 |
| Django 검사 시 504 `AI_TIMEOUT` | 추론이 5초를 넘음 | GPU로 실행 중인지 `/health`의 `device` 확인 |
| Docker에서 ai-slow 실험이 `AI_TIMEOUT`으로 실패 | `docker update --cpus 0.5`면 CPU 추론이 5초를 넘음 (12/21 김주한 PC 재현) | 팀 실험 조건은 `--cpus 1`. 그래도 PC에 따라 4.5초대로 5초에 가까울 수 있다 |

## 8. GitHub에 올리지 않는 것

- 가중치 `*.pt` (NDA)
- 가상환경 `.venv/`
- 테스트 이미지 (NDA 데이터)

push 전에 `git status`로 위 파일이 없는지 확인한다.

## 9. 아직 확인하지 않은 것 (미검증)

- 이물 없는 사진으로 "검출 없음" 확인 (v4_1s용 사진 없음, 모델 담당)
- 10초보다 짧게 쉴 때 GPU 절전 여부
- Python 3.10 환경에서 설치
