# 조각김치 이물검출 검사 서비스

학습한 이물검출 모델(YOLO)을 웹 검사 서비스로 연결하는 저장소입니다.
검사 화면에서 사진을 올리면 Django(DRF)가 검사 요청을 접수하고, Celery worker가 AI 서버(FastAPI)에 추론을 맡긴 뒤 결과를 DB에 저장합니다. 화면은 결과가 나올 때까지 상태를 조회해 판정(OK·NG)과 검출된 이물을 보여 줍니다.

16회차(12/31)부터는 **산업용 카메라로 촬영 → Jetson에서 추론 → Raspberry Pi 신호등 표시 → 대시보드(Lakehouse Gold)**까지 버튼 한 번으로 이어집니다.

> **교과 7·8 최종본(10/21)은 [`kimchi_78/`](kimchi_78/) 폴더에 있습니다.**
> 교과 7 라벨링 프로그램(`subject7_kimchi_labeling`)과 교과 8 객체검출 모듈(`subject8_kimchi_detection`) 10/21 발표 시점 그대로입니다.
> 시연 동영상: https://www.youtube.com/watch?v=P24SH9Q0_8k
> 이후 모델 실험(v4_1s 등)은 [`model/subject8_kimchi_detection/`](model/subject8_kimchi_detection/)에서 이어집니다.

---

## 1. 폴더 구조

```text
4_Vison/
├─ drf/                     Django + DRF 서버 (포트 8000)
│  ├─ config/               설정(settings.py)·주소(urls.py)·Celery 설정
│  ├─ kimchi/               검사 화면·업로드·검사 접수·상태 조회·대시보드, worker 작업(tasks.py)
│  ├─ accounts/             토큰 발급 (장치 연결용)
│  └─ ai_gateway/           AI 서버 호출 담당
├─ ai_service/              FastAPI AI 서버 (포트 8001, YOLO 추론)
├─ model/
│  └─ subject8_kimchi_detection/   YOLO 학습·평가 코드와 실험 기록
├─ scripts/                 실험 스크립트 (smoke_test·load_test)
├─ k8s-monitoring/          K8s(minikube) 실행 설정 00~11 (DB·Redis·AI·Django·Worker·Prometheus·Grafana·HPA)
├─ monitoring/              Prometheus 수집 설정·Grafana 대시보드 (compose용)
├─ edge16-light/            Raspberry Pi 신호등 서버 (16회차)
├─ .github/workflows/       GitHub Actions CI (ai-ci.yml: FastAPI 빌드·검사)
├─ ci/                      CI에서 쓰는 FastAPI 검사 도구 (probe.py)
├─ deploy/                  CI 통과 이미지를 EC2에 배포하는 스크립트 (send·update·watch)
├─ docs/
│  ├─ 작업문서/             진행 중 문서 (요구사항·데이터·KPI·ERD·API·실행검증 등)
│  └─ 최종산출물/           제출용 문서
├─ kimchi_78/               교과 7·8 최종본 (10/21)
├─ docker-compose.yml       컨테이너 5개 실행 설정 (worker는 Celery Beat 포함, 12/31)
└─ .env.example             실행 설정 예시 (복사해서 .env로 사용)
```

## 2. 검사 흐름 (비동기)

```text
[검사 화면] 사진 업로드 → 검사 버튼
   │ POST /inspector/inspect/
   ▼
[Django]  검사 요청 저장(PENDING) → Redis 대기열에 넣기 → 202 + job_id 바로 응답
   │
   ▼
[Redis]   대기열
   │
   ▼
[worker]  작업 꺼내기(RUNNING) → AI 서버에 사진 전송 (X-Job-Id)
   │
   ▼
[FastAPI] YOLO 추론 → 검출 결과
   │
   ▼
[worker]  판정(OK·NG) → DB 저장 (SUCCESS / FAILED)

[검사 화면] 1초마다 GET /inspector/inspect/<job_id>/ → 끝나면 결과 표시
```

### 2-1. 엣지 연동 흐름 (16회차, 12/31)

```text
[검사 화면] "카메라 촬영 후 검사" 버튼
   │ http://127.0.0.1:18090/shoot
   ▼
[Windows 촬영 서버] win_camera.py → 산업용 카메라 촬영 (센서 ROI 적용)
   │ 사진 업로드 (folder_name: camera) → 검사 접수
   ▼
[Django → Redis → worker]  위 흐름과 같음
   │
   ▼
[Jetson] FastAPI <JETSON_IP>:8001 → YOLO 추론
   │
   ▼
[worker]  판정 → PostgreSQL 저장
   │
   ├─▶ [검사 화면] OK·NG 표시
   └─▶ [Raspberry Pi] GET /api/jobs/ (SSH 터널) → 신호등 (같은 검사 ID)
```

### 2-2. 대시보드 자동 갱신 (Lakehouse, 12/31)

```text
[worker 안 Celery Beat] 60초마다 → DB 결과를 Bronze(JSONL) → Silver(Parquet) → Gold(마트)로 갱신
   (새 검사가 없으면 건너뜀)
[대시보드] 30초마다 /dashboard/stats/ → 최근 30일은 Gold 기준, 그 밖의 기간은 DB에서 바로 계산
```

- 상태: `PENDING`(대기) → `RUNNING`(처리 중) → `SUCCESS`(완료) / `FAILED`(실패)
- 10분 넘게 끝나지 않은 작업은 `FAILED`로 바꿉니다.
- 모든 로그에 같은 `job_id`가 찍혀서, 화면·Django·worker·AI 서버 로그를 한 건으로 이어 볼 수 있습니다. 로그 시각은 한국 시간(`+09:00`)입니다.

---

## 3. 실행 (Docker)

컨테이너 5개로 실행합니다: `db`(PostgreSQL) · `redis` · `fastapi` · `django` · `worker`

### 3-1. 설정 파일 만들기 (처음 한 번)

```bash
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(50))"
```

`.env`에서 아래 값을 채웁니다.

| 항목 | 넣을 값 |
|---|---|
| `SECRET_KEY` | 위에서 출력된 키 |
| `POSTGRES_PASSWORD` | 새 비밀번호 (예전 비밀번호 쓰지 않기) |
| `KIMCHI_MODEL_DIR` | 모델 파일(.pt)이 있는 폴더. WSL에서는 `/mnt/d/...` 형식 (Windows 경로 `D:\...` 안 됨) |
| `KIMCHI_MODEL_FILE` | 모델 파일 이름 (예: `kimchi_yolo_v4_1s.pt`) |

> `.env`는 Git에 올리지 않습니다. 모델 파일(.pt)도 이미지에 넣지 않고, 실행할 때 읽기 전용으로 연결합니다.

### 3-2. 빌드하고 켜기

```bash
docker compose config --quiet          # 설정 문법 확인 (아무것도 안 나오면 정상)
docker compose build
docker compose up -d db redis
docker compose run --rm django python manage.py migrate
docker compose up -d
docker compose ps                       # 5개 모두 Up
```

관리자 계정 (처음 한 번):

```bash
docker compose run --rm django python manage.py createsuperuser
```

### 3-3. 자주 쓰는 명령

| 상황 | 명령 |
|---|---|
| 코드를 바꾼 뒤 반영 | `docker compose up -d --build django worker fastapi` |
| `.env`를 바꾼 뒤 반영 | `docker compose up -d --force-recreate` |
| 로그 보기 | `docker compose logs --no-log-prefix worker fastapi` |
| 한 건 따라가기 | `docker compose logs --no-log-prefix django worker fastapi \| grep <job_id>` |
| 멈추기 | `docker compose stop` |

> ⚠️ `docker compose down -v`는 쓰지 않습니다. DB 데이터가 지워집니다.
> 다른 실습 컨테이너가 8000·8001·5433·6379 포트를 쓰고 있으면 먼저 멈춥니다.

### 3-4. Kubernetes (minikube)로 실행

13회차부터는 K8s로도 실행합니다. 클러스터 `kimchi-k8s`, Namespace `kimchi`.

```bash
k() { minikube -p kimchi-k8s kubectl -- --context=kimchi-k8s "$@"; }
k -n kimchi get pods                              # 모두 Running
k -n kimchi port-forward svc/django 18000:8000    # 검사 화면 http://localhost:18000/inspector/
```

처음 배포하는 순서(모델 복사·Secret·yaml 00~11): [`k8s-monitoring/README.md`](k8s-monitoring/README.md)

> ⚠️ 이미 돌아가는 클러스터에 `k apply -f k8s-monitoring/08-worker.yaml`을 다시 하지 않습니다. `set env`로 바꾼 `AI_SERVICE_URL`(Jetson 주소)과 `set image`로 바꾼 이미지가 처음 값으로 돌아갑니다. worker 명령만 바꿀 때는 `k patch`를 씁니다.
> worker 명령은 `celery -A config worker -B -s /tmp/celerybeat-schedule -l info`입니다 (`-B` = 대시보드 자동 갱신용 Beat, 12/31).

### 3-5. 엣지 연동 실행 (카메라 · Jetson · Pi, 16회차)

| 창 | 하는 일 | 포트 |
|---|---|---|
| WSL 창 1 | Django port-forward | 18000 |
| WSL 창 2 | Pi 터널 (`-R 18000`, `-L 18080`) | 18080 |
| WSL 창 3 | Pi 접속 → `edge16-light/app.py` | Pi 8080 |
| PowerShell | 촬영 서버 `win_camera.py --serve` | 18090 |
| Chrome | 검사 화면 + Pi 신호등(`http://127.0.0.1:18080`) | — |

- Jetson의 AI 서버(8001)는 이미 켜져 있고, worker의 `AI_SERVICE_URL`이 Jetson 주소여야 합니다.
- `win_camera.py`는 카메라 SDK가 필요해 **Git에 올리지 않고 각자 Windows PC(`edge16-03-win`)에 둡니다.** 카메라 ROI 값은 Galaxy Viewer에서 잡은 값을 파일 안 `DEFAULT_ROI`에 넣습니다. 촬영 서버를 켤 때는 Galaxy Viewer를 닫아 둡니다.
- 켜는 순서·확인 방법·막힐 때: [`docs/작업문서/16_엣지연동_실행가이드.md`](docs/작업문서/16_엣지연동_실행가이드.md)

---

## 4. 동작 확인

```bash
curl http://127.0.0.1:8001/health
```

`"mode":"yolo"`가 나와야 합니다. Django 쪽은 `curl http://127.0.0.1:8000/health/`로 DB·Redis가 모두 `ok`인지 봅니다. `"mode":"dummy"`면 모델 경로가 틀린 것이고, 이때 검사하면 **가짜 결과가 저장**됩니다. `.env`의 `KIMCHI_MODEL_DIR`·`KIMCHI_MODEL_FILE`을 고친 뒤 `docker compose up -d --force-recreate fastapi`를 실행합니다.

| 화면 | 주소 |
|---|---|
| 검사 화면 | http://127.0.0.1:8000/inspector/ |
| 대시보드 (관리자) | http://127.0.0.1:8000/dashboard/ |
| Django 관리자 | http://127.0.0.1:8000/admin/ |

> 한 번에 올릴 수 있는 사진은 100장까지입니다.

---

## 5. 주요 API

| 메서드 | 주소 | 설명 |
|---|---|---|
| POST | `/accounts/login/` | 로그인 (세션) |
| POST | `/inspector/images/` | 사진 업로드 (form-data `images`, `folder_name`) |
| GET | `/inspector/images/` | 올린 사진 목록 |
| POST | `/inspector/inspect/` | 검사 접수 → **202** `{job_id, status: "PENDING"}` |
| GET | `/inspector/inspect/<job_id>/` | 검사 상태·결과 조회 |
| GET | `/dashboard/stats/` | 대시보드 통계. 최근 30일이면 Lakehouse Gold 기준(`source: "gold"`, `gold` 안에 스냅샷 번호·갱신 시각·결과 수), 그 밖은 DB에서 계산(`source: "db"`) (12/31) |
| GET | `/health/` | Django가 DB·Redis에 닿는지 (`ok`/`fail`, 로그인 없음) |
| GET | `/api/jobs/` | 최근 검사 10건 `id`·`status`·`decision` (Raspberry Pi 신호등용, `Bearer PI_READ_TOKEN`, 12/30) |

| 응답 | 뜻 |
|---|---|
| 202 | 접수됨. 상태 조회로 결과를 기다림 |
| 200 | 이미 검사한 사진. 저장된 결과를 바로 돌려줌 |
| 409 | 같은 `request_id`로 이미 접수됨 |
| 503 `QUEUE_UNAVAILABLE` | Redis에 연결 안 됨. 접수하지 않음 |

오류 응답 형식 (모든 API 공통):

```json
{"error": {"code": "AI_SERVER_DOWN", "message": "AI 서버에 연결할 수 없습니다"}}
```

자세한 요청·응답: [`docs/최종산출물/04_API명세서.md`](docs/최종산출물/04_API명세서.md)

---

## 6. 실험 스크립트

모니터링 실험(정상 검사·연속 검사·장애 상황)용 도구입니다. 화면과 똑같은 HTTP 요청을 바깥에서 보냅니다.

| 파일 | 하는 일 |
|---|---|
| `scripts/smoke_test.py` | 조건마다 1건 → PASS / FAIL |
| `scripts/load_test.py` | 여러 건을 한꺼번에 → 건별 시간표 |

사용법: [`scripts/README.md`](scripts/README.md)

## 6-1. 모니터링 · CI/CD

| 항목 | 내용 |
|---|---|
| 모니터링 | Prometheus가 Django·worker·FastAPI(Jetson 포함) 지표를 모으고 Grafana 대시보드로 봅니다. compose는 `monitoring/`, K8s는 `k8s-monitoring/09·10` |
| CI | `ai_service/`·`ci/`·`deploy/`가 바뀐 push에서 GitHub Actions(`ai-ci.yml`)가 FastAPI를 빌드하고 `ci/probe.py`로 검사 |
| CD | CI가 통과하면 `deploy/watch.sh`가 확인하고 EC2에 배포 (`send.sh` → `update.sh`) |

자세한 내용: [`docs/최종산출물/10_시스템모니터링및최적화보고서.md`](docs/최종산출물/10_시스템모니터링및최적화보고서.md), [`docs/최종산출물/12_서비스배포및운영보고서.md`](docs/최종산출물/12_서비스배포및운영보고서.md)

---

## 7. 문서

| 위치 | 내용 |
|---|---|
| [`docs/작업문서/`](docs/작업문서/) | 요구사항·화면설계, 데이터정의서, KPI, ERD, 테이블명세서, 실행검증, DB 설계, API 명세서, 공통개발규약, 13 K8s 실험결과, 14 CI/CD, 15 장비 세팅, 16 엣지 연동(Jetson·Pi·카메라) 계획서·실행 가이드, 작성 이력 |
| [`docs/최종산출물/`](docs/최종산출물/) | 제출용 문서 00~12 (기능정의서, ERD, 테이블명세서, API명세서, 화면설계서, 실행검증, 공통개발규약, AI 모델 계획·실험, 모니터링, Edge AI·장비 연동, 배포·운영). 목록은 [`00_문서구성.md`](docs/최종산출물/00_문서구성.md) |

---

## 8. 교과 8 — YOLO 학습·평가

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

## 9. 데이터 보안 및 NDA 지침

* 기업 제공 원본 데이터셋(`.jpg`, `.png`, `.txt`), 학습 가중치(`.pt`·`.onnx`), 시각화 결과물은 보안 및 NDA 규정에 따라 Git 추적에서 제외됩니다.
* `.env`(비밀 키·DB 비밀번호), `db.sqlite3`, `.venv/`, 업로드 사진(`drf/media/`), Lakehouse 산출물(`drf/lake/`), 실험 결과(`scripts/results/`)도 Git에 올리지 않습니다.
* 팀원은 `.env.example`을 복사해 각자 `.env`를 만듭니다.
* 캡처에 김치 사진이 보이면 흐리게, 토큰·쿠키·비밀번호가 보이면 가린 뒤 공유합니다.
* 문서와 캡처에 Jetson·Raspberry Pi의 실제 IP, 계정 비밀번호, SSH 키를 쓰지 않습니다. `<JETSON_IP>`, `<PI_IP>`로 적습니다 (12/31).
* 카메라로 찍은 사진(Windows `photos\`)은 Git에 올리지 않습니다. 문서의 카메라 검사 그림은 배추 이미지를 가리고 AI 검출 박스·라벨만 남깁니다 (12/31).
