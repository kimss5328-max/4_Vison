# 14. STEP 01 기존 모델 · 추론 코드 확인 표

- 작성: 김주한 · 2026-12-08 (v2: 김도은 님 `handoff_v4_1` 반영)
- 근거: `handoff_v4_1/README.txt`·`versions.txt`·`sha256.txt`, 가중치 안의 학습 기록(`train_args`), `configs/dataset.yaml`, `ai_service/main.py` (`feature/ai-service` 85eeb5b), `drf/ai_gateway/services.py` (`feature/drf-setup`)
- ✅ 확인 / ⬜ 팀 결정 대기 / **미검증** = 실행으로 확인 못 함

## 1. 모델

| 항목 | 값 | 근거 | 확인 |
| --- | --- | --- | --- |
| 서비스에 쓸 모델 | `baseline_v4_1` (김도은 추천) | handoff README 1 | ⬜ 15번에서 확정 |
| 가중치 파일 | `kimchi_v4_1_best.pt` (5,723,930 bytes, Git 제외) | handoff zip | ✅ 받음 |
| 서버가 읽는 경로 | `KIMCHI_MODEL_PATH`로 지정. 지정 안 하면 코드 기본값 `model/subject8_kimchi_detection/models/final/final_best.pt` | `main.py` `MODEL_PATH` | ✅ |
| 파일 확인값 | sha256 `c32da1cc8ecf5bc39c9ea5e0e7dbba5df2f79a72eac024bea093f37ec8bc885a` | sha256.txt | ✅ 받은 파일과 일치 |
| 구조·학습 조건 | yolo11n · imgsz 1920 · 100 epoch · batch 3 · seed 0 · iou 0.7 · 데이터 `configs/dataset_v4_1.yaml` | 가중치 `train_args` | ✅ |
| 학습 일시 | 2026-12-08 14:10 | 가중치 `date` | ✅ |
| 성능 | 고정 평가셋(v4 val 100장) 병해·갈변 F1 0.400 (지금까지 최고) | handoff README 1 | ✅ (기록값) |
| 예전 `final_best.pt`와 비교 | 안 함 (모델 담당 확인 사항) | handoff README 1 | ⬜ 15번 결정 1 |

## 2. 클래스 0~6

| class_id | label (가중치 안 names) | 서비스 conf (김도은 제안) |
| --- | --- | --- |
| 0 | 나뭇잎·종이류 | 0.50 |
| 1 | 플라스틱·돌·금속류 | 0.50 |
| 2 | 나뭇가지류 | 0.50 |
| 3 | 벌레류 | 0.50 |
| 4 | 고무장갑 (v2부터 라벨 없음, 사실상 검출 안 됨) | 0.50 |
| 5 | 병해·갈변 | **0.30** |
| 6 | 파·고추 | 0.50 |

- 가중치 안 names가 `configs/dataset.yaml`, 02 데이터정의서 클래스표와 같다 ✅
- FastAPI는 names를 `label`로 그대로 보낸다.

## 3. 추론 설정

| 설정 | 학습·평가 | 서비스 코드 | 같은가 |
| --- | --- | --- | --- |
| imgsz | 1920 | 1920 (`main.py` `IMGSZ`) | ✅ |
| iou (NMS) | 0.7 | 0.7 (Ultralytics 기본값) | ✅ |
| conf | 클래스별 (5번 0.30, 나머지 0.50) | FastAPI `CONF_MIN` 0.10 → Django 단일 threshold 0.5 | ⬜ 아래 |
| 장치 | — | GPU 자동 (`torch.cuda.is_available()`) | — |

- 서비스에서 conf는 두 단계다. FastAPI가 0.10 미만을 버리고, Django가 `INSPECT_THRESHOLD`(0.5) 하나로 `is_valid`와 OK/NG/UNKNOWN을 정한다.
- 클래스별 conf(병해 0.30)를 쓰려면 **Django `_parse_detections` 수정**이 필요하다 (FastAPI는 수정 불필요, 0.10 < 0.30). 15번 팀 결정.
- `MODEL_KEY`: 코드·DB 시드 모두 `kimchi_yolo_v1`. 유지할지 새 이름으로 바꿀지 ⬜ 15번 (바꾸면 `main.py`와 AIModel 시드를 같이 바꿔야 함, 다르면 Django 502).

## 4. 라이브러리 버전

| 항목 | 학습 (김도은) | AI 서버 (김주한 PC) |
| --- | --- | --- |
| Python | 3.10.12 | 3.14.7 |
| PyTorch | 2.14.1+cu130 | 2.14.1+cu130 (CUDA True) |
| Ultralytics | 8.4.190 | 8.4.175 |
| OpenCV | — | 5.0.0.93 |
| FastAPI / uvicorn | — | 0.162.5 / 0.54.0 |
| GPU | — | RTX 3060 12GB, 드라이버 610.88 |

- Ultralytics 버전이 다르지만, 8.4.190으로 저장한 가중치를 **8.4.175에서 로드·추론 성공** ✅ (클라우드 CPU에서 확인, 결과 같음) → `requirements.txt` 그대로.

## 5. 테스트 이미지 (18번)

| 구분 | 파일 | 정답 |
| --- | --- | --- |
| 이물 있음 | `250424_143423334547.jpg` (교과 7 FINAL) | 5개: class 0 ×2, 1, 2, 3 |
| 이물 없음 (팀 라벨 기준) | `250410_155734186034.jpg` (handoff, 배추 + 고무장갑 조각) | 0개 (고무장갑은 v2부터 배경) |
| 잘못된 파일 | `test_not_image.txt` | 400 NOT_IMAGE |

- 사진은 NDA 데이터라 GitHub에 올리지 않는다.

## 6. Django Mock 위치

| 항목 | 현재 상태 |
| --- | --- |
| Django가 AI를 부르는 곳 | `drf/ai_gateway/services.py` `request_predict()` → `AI_SERVICE_URL`(기본 `http://127.0.0.1:8001`) `/predict`, timeout 5초 |
| Mock(더미) 위치 | Django에는 없음. **FastAPI `main.py`가 가중치가 없으면 더미 모드**(고정 결과 3개) |
| 실제 YOLO 전환 | `KIMCHI_MODEL_PATH`로 v4_1 경로 지정(또는 기본 경로에 복사) 후 재시작 → `/health`의 `mode`가 `yolo` |
| 브랜치 | `feature/ai-service`는 `drf-setup`과 충돌 없이 합쳐짐 확인 |
