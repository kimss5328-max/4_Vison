# 실험 스크립트 (scripts/)

AI 파이프라인 시나리오 실험용 도구 2개입니다. 화면이 보내는 것과 **똑같은 HTTP 요청**을 바깥에서 보내고, 결과를 모아 줍니다.

- 작성: 김도은 (AI Model) · 2026-12-17
- 근거: 모니터링 계획 md 4절 「실험 스크립트 시안(12/17)」
- 수업 자료: 12-1 STEP 7, 12-2 1절, 12-4 3절, 12-5 4절

---

## 1. 파일 구성

```
scripts/
├── _common.py       로그인·업로드·접수·조회 (두 스크립트가 공유)
├── smoke_test.py    조건마다 1건 → PASS / FAIL
├── load_test.py     여러 건을 한꺼번에 → 건별 표 + 요약
└── results/         실행 결과 JSON (.gitignore, Git 제외)
```

`drf/` 안이 아니라 저장소 맨 위에 둡니다. Django 코드가 아니라 **바깥에서 사용자처럼 요청을 보내는 도구**이기 때문입니다. 수업 실습(`ai_monitoring_lab`)에도 같은 이름의 파일이 있어서, 저장소 안에 따로 두면 어느 서버를 시험하는지 헷갈리지 않습니다.

## 2. 준비

### 서버 올리기

```bash
cd ~/kimchi_drf
docker compose up -d
docker compose ps          # 5개가 Up
curl -s localhost:8001/health
```

`{"mode":"yolo"}` 여야 합니다. `"dummy"` 면 `.env`의 `KIMCHI_MODEL_DIR`·`KIMCHI_MODEL_FILE`이 틀린 것입니다.

### 환경변수

```bash
cd ~/kimchi_drf
source drf/.venv/bin/activate
export KIMCHI_TEST_USER=아이디
export KIMCHI_TEST_PASSWORD=비밀번호
```

| 변수 | 기본값 | 언제 바꾸나 |
|---|---|---|
| `KIMCHI_TEST_USER` | 없음 (필수) | — |
| `KIMCHI_TEST_PASSWORD` | 없음 (필수) | — |
| `KIMCHI_BASE_URL` | `http://127.0.0.1:8000` | Docker가 아니라 호스트에서 `runserver 8080`으로 띄웠을 때 |
| `KIMCHI_AI_URL` | `http://127.0.0.1:8001` | AI 서버 포트를 바꿨을 때 |

비밀번호를 코드에 쓰지 않는 건 규약입니다 (`.env`·비밀번호·토큰은 Git·AI에 올리지 않음).

### 사진

김치 사진은 NDA 자료라 **저장소 밖**에 둡니다. 실행할 때 경로로 넘깁니다.

## 3. 실행

### smoke_test.py — 조건마다 1건

```bash
python scripts/smoke_test.py normal     "/사진폴더"
python scripts/smoke_test.py ai-slow    "/사진폴더"
python scripts/smoke_test.py ai-down    "/사진폴더"
python scripts/smoke_test.py redis-down "/사진폴더"
python scripts/smoke_test.py all        "/사진폴더"   # 넷을 차례로
```

| 조건 | 사람이 할 일 | 기대 결과 |
|---|---|---|
| `normal` | 없음 | 202 → SUCCESS |
| `ai-slow` | `docker update --cpus 1 kimchi_fastapi` | 202 → SUCCESS (시간만 증가) |
| `ai-down` | `docker compose stop fastapi` | 202 → FAILED |
| `redis-down` | `docker compose stop redis` | **503** (202가 나오면 안 됨) |

컨테이너를 끄고 켜는 건 **스크립트가 안내만 하고 사람이 직접** 합니다. 스크립트가 Docker를 다루면 실수로 다른 컨테이너를 끄거나 볼륨을 지울 위험이 있습니다 (`down -v` 금지).

1건씩만 보내는 이유는 조건 하나만 바꿔서 원인을 분명히 보기 위해서입니다. 여러 건이 섞이면 느려진 이유가 조건 때문인지 쌓여서인지 구분이 안 됩니다.

### load_test.py — 여러 건 한꺼번에

```bash
python scripts/load_test.py "/사진폴더" --count 20
python scripts/load_test.py "/사진폴더" --count 5 --pause    # worker-down용
```

| 옵션 | 뜻 | 기본값 |
|---|---|---|
| `--count` | 검사 요청 건수 | 20 |
| `--timeout` | 전체 대기 제한 (초) | 180 |
| `--pause` | 요청 전후로 멈춤 — worker를 끄고 켜는 실험용 | 꺼짐 |

순서는 **사진을 먼저 다 올리고 → 요청을 연달아 보내고 → 전부 끝날 때까지 조회**입니다. 업로드 시간이 검사 시간에 섞이지 않게 하려는 것입니다.

## 4. 시나리오 대응

| # | 시나리오 | 명령 | 담당 |
|---|---|---|---|
| ① | normal | `smoke_test.py normal` | 권지현 |
| ② | overload | `load_test.py --count 20` | 권지현 |
| ③ | worker-down | `load_test.py --count 5 --pause` | 김성섭 |
| ④ | ai-slow | `smoke_test.py ai-slow` | 김도은 |
| ⑤ | ai-down | `smoke_test.py ai-down` | 김도은 |
| ⑥ | redis-down | `smoke_test.py redis-down` | 김성섭 |

## 5. 결과 파일

실행할 때마다 `scripts/results/`에 JSON이 쌓입니다.

```
results/20261217_133752_smoke_normal.json
results/20261217_134210_load_20.json
```

job_id와 사진 이름이 들어가므로 **Git에 올리지 않습니다** (`.gitignore`에 `scripts/results/`).

같은 job_id로 worker 로그를 찾으면 7구간을 계산할 수 있습니다.

```bash
docker compose logs worker | grep "<job_id>"
```

## 6. 들어간 안전장치

| 장치 | 이유 |
|---|---|
| 시작 전 AI `/health`가 `yolo`인지 확인, `dummy`면 중단 | 12/16에 모델 경로 문제로 더미가 켜져 가짜 박스·14ms가 SUCCESS로 저장된 적이 있음. 측정값이 진짜인지 스크립트가 먼저 보장 |
| 사진 이름 앞에 실행 번호 (`smk1217133750_001_…`) | 같은 이름은 저장을 건너뛰고, 이미 검사한 사진은 AI를 부르지 않고 저장된 결과(200)를 돌려줌 → 측정이 안 됨 |
| 접수가 200이면 `ALREADY_INSPECTED`로 FAIL 처리 | 위 장치가 실패했다는 신호 |
| 실행할 때마다 새로 로그인 | 세션이 10분 뒤 끊겨 401이 나는 문제 (12/16 발견) |
| 조회 간격 1초 · 제한 60초 | 화면(`inspector.js`)과 같은 조건으로 재기 위해 |

## 7. 12/17 동작 확인

| 항목 | 결과 |
|---|---|
| 환경 | Docker compose 5개 (db·redis·fastapi·django·worker), CPU 추론 |
| 모델 | `kimchi_yolo_v4_1s`, `mode: yolo` |
| `smoke_test.py normal` | **PASS 1/1** — 접수 115.6ms, 결과까지 1,072.7ms, 판정 NG / 검출 6개 |
| `load_test.py --count 5` | **5/5 SUCCESS** — 접수 평균 64.4ms, 완료 평균 1,022.2ms / 최대 1,291.8ms. 1건만 16.9ms인 것은 조회 간격(1초)에 처음 걸린 것이고 실제 추론 시간이 아님 |
| `smoke_test.py ai-slow` | **PASS** — `--cpus 1`에서 2,089ms (normal 1,073ms의 약 2배), 판정 NG / 검출 6개 그대로. `--cpus 0.5`는 5초를 넘겨 AI_TIMEOUT으로 FAILED, `--cpus 2`는 1,075ms로 변화 없음 |
| `smoke_test.py ai-down` | **PASS** — FAILED로 끝나고 가짜 OK·NG 없음 |
| `smoke_test.py redis-down` | **PASS** — 503 `QUEUE_UNAVAILABLE`. 다만 **7,757ms** 걸림 (Celery가 브로커 연결을 재시도하는 시간). 계획서의 "바로 알림"과 달라 팀 확인 필요 |
| `load_test.py --count 20` | **PASS** — 20건 전부 접수 202(평균 62.5ms / 최대 67.7ms), 전부 SUCCESS, 실패·타임아웃 0. 완료 평균 1,606.6ms / 최대 2,644.6ms. 7번째 건부터 완료가 1.9초대로 뛰어 **큐 대기가 생기는 지점**이 보임. 다만 완료ms는 조회를 시작한 뒤부터 센 값이라 실제 큐 대기 시간이 아님 — 정확한 구간은 `durations_ms`·로그로 봐야 함 |
| `load_test.py --count 5 --pause` | **PASS** — worker를 끈 상태에서도 접수 5건 전부 202, 유실 없음. worker를 켜자 5건 모두 SUCCESS. Redis를 끄면 503인 것과 대비 |

접수(202)와 결과 조회가 나뉘어 동작하는 것까지 확인했습니다. 시나리오 실험은 12/18에 진행합니다.

## 8. 아직 정하지 않은 것

- Django `/health/`는 12/17에 만들었습니다 (`kimchi/health.py` — DB·Redis `ok`/`fail`, 하나라도 죽으면 503). 스크립트가 시작 전에 이것도 확인할지는 미정입니다. 지금은 AI `/health`만 봅니다.
- `GET /inspector/inspect/<job_id>/`의 SUCCESS 응답에 `durations_ms`가 없습니다. 추가되면 `load_test.py`가 7구간을 결과 파일에 바로 기록합니다 (받을 준비는 되어 있음).
- 기본 건수(20건)와 조회 제한(60초)은 첫 실행 결과를 보고 조정합니다.