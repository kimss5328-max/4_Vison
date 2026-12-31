# 16회차 DB · ERD · Data Mart 정리 (12/31)

작성: 권지현 · 대상: 팀 공유 (김성섭 님 공부용)
기준 브랜치: `feature/edge16-pi-api` (12/31 16-4 Lakehouse 자동 갱신 반영)

> 한 줄 요약: **테이블·컬럼·마이그레이션은 하나도 바뀌지 않았다.** 바뀐 것은 원래 있던 `kimchi_martsnapshot`에 **worker(Celery Beat)가 1분마다 확인해 새 결과가 있을 때만 행을 쓰게 된 것**, 그리고 대시보드가 **Gold(Mart) 파일을 먼저 읽게 된 것**이다.

---

## 목차

1. 전체 흐름
2. 논리 ERD (운영 DB)
3. 테이블 관계와 삭제 규칙
4. Lakehouse 계층 (Bronze · Silver · Gold)
5. Data Mart 설계
6. 16-4에서 바뀐 점 (DB 관점)
7. 검증 항목 (S1~S5, V1~V9)
8. 직접 확인하는 방법
9. 한계와 다음에 할 일
10. 참고 문서·코드

---

## 1. 전체 흐름

```mermaid
flowchart LR
    CAM["카메라 촬영<br>win_camera.py"] -->|업로드 folder_name=camera| UI[(kimchi_uploadedimage)]
    UI --> JOB[(kimchi_inspectionjob)]
    JOB -->|worker → Jetson 추론| EV[(kimchi_inferenceevent)]
    EV --> DET[(kimchi_detectionresult)]
    JOB -.->|GET /api/jobs/| PI["Pi 신호등"]

    subgraph BEAT["worker 안 Celery Beat · 60초마다 (12/31)"]
        B["Bronze<br>JSONL 4개"] --> S["Silver<br>Parquet 2개"] --> G["Gold(Mart)<br>Parquet+JSON 2종"]
    end

    EV --> B
    JOB --> B
    DET --> B
    UI --> B
    G --> SNAP[(kimchi_martsnapshot<br>실행 기록 1행)]
    G -->|source: gold| DASH["관리자 대시보드<br>30초마다 갱신"]
    EV -.->|Gold 없을 때 source: db| DASH
```

- 실선: 평소 흐름 / 점선: 읽기만 하거나 대신 쓰는 경로
- `drf/lake/` 아래 파일은 GitHub에 올리지 않는다 (`.gitignore`의 `lake/`). K8s에서는 PVC `kimchi-lake`에 저장된다.

---

## 2. 논리 ERD (운영 DB)

실제 테이블 이름은 Django 규칙에 따라 `kimchi_` + 모델 이름(소문자)이다. 예: `InspectionJob` → `kimchi_inspectionjob`.

```mermaid
erDiagram
    USER ||--o{ UPLOADED_IMAGE : uploads
    USER ||--o{ INSPECTION_JOB : requests
    UPLOADED_IMAGE ||--o{ INSPECTION_JOB : "inspected by"
    INSPECTION_JOB ||--o| INFERENCE_EVENT : result
    AI_MODEL ||--o{ INFERENCE_EVENT : predicts
    INFERENCE_EVENT ||--o{ DETECTION_RESULT : has

    USER {
        int user_id PK
        string username UK
        string password
        bool is_director
        datetime date_joined
    }
    UPLOADED_IMAGE {
        int image_id PK
        int user_id FK
        string folder_name "카메라 사진은 camera"
        string original_name
        string file_path
        datetime uploaded_at
    }
    AI_MODEL {
        int model_id PK
        string model_key
        string version
        string status
    }
    INSPECTION_JOB {
        uuid job_id PK
        string request_id UK
        int user_id FK
        int image_id FK
        string status "PENDING RUNNING SUCCESS FAILED"
        json durations_ms "NULL 허용"
        datetime created_at
    }
    INFERENCE_EVENT {
        int result_id PK
        string event_id UK
        uuid job_id FK "UNIQUE"
        int model_id FK
        string decision "OK NG UNKNOWN"
        float threshold
        datetime recorded_at
    }
    DETECTION_RESULT {
        int id PK
        int inference_event_id FK
        int class_id "0~6"
        string label
        float confidence
        json box
        bool is_valid
    }
    MART_SNAPSHOT {
        int id PK
        datetime generated_at
        int source_count
        string output_dir
        json summary
    }
```

- PK 기본키 / FK 외래키 / UK 고유값. NULL 허용 컬럼은 `durations_ms` 하나뿐이다.
- `MART_SNAPSHOT`은 다른 테이블과 연결선이 없는 **독립 테이블**이다. Mart를 만들 때마다 실행 기록과 검증 결과를 1행 남긴다.
- Device 테이블은 12/10에 삭제했다 (migration 0010).

### `kimchi_martsnapshot` 컬럼 (16-4에서 자동으로 쓰기 시작한 테이블)

| 컬럼 | 자료형 | 뜻 | 제약 |
|---|---|---|---|
| `id` | int | 스냅샷 번호 | PK |
| `generated_at` | timestamptz | 집계 실행 시각 | INDEX `ix_mart_generated` |
| `source_count` | int | 집계에 쓴 원본 `InferenceEvent` 건수 | CHECK `ck_mart_source_count_0` (0 이상) |
| `output_dir` | varchar(255) | Mart 파일 폴더 (`drf/` 기준, 예: `lake/mart/20261231_132339`) | |
| `summary` | jsonb | 기간(`period`), Mart별 행 수·합계, 검증 결과(`passed`, `checks`) | |

---

## 3. 테이블 관계와 삭제 규칙

| 관계 | 유형 | 이유 |
|---|---|---|
| User → UploadedImage | 1:N | 한 사용자가 이미지를 여러 장 올린다 |
| User → InspectionJob | 1:N | 한 사용자가 검사를 여러 번 요청한다 |
| UploadedImage → InspectionJob | 1:N | 같은 이미지를 다시 검사할 수 있다 |
| InspectionJob → InferenceEvent | 1:0..1 | 성공하면 결과 1건, FAILED면 없음. `job_id` UNIQUE로 1건을 넘지 않게 막음 |
| AIModel → InferenceEvent | 1:N | 한 모델로 여러 번 추론한다 |
| InferenceEvent → DetectionResult | 1:N | 결과 1건에 이물이 0~N개 |

- **PROTECT:** User · UploadedImage · AIModel은 검사 기록이 있으면 지울 수 없다.
- **CASCADE:** InspectionJob → InferenceEvent → DetectionResult는 한 세트라 같이 지워진다.

---

## 4. Lakehouse 계층 (Bronze · Silver · Gold)

| 계층 | 위치 | 파일 | 만드는 함수 (담당) | 규칙 |
|---|---|---|---|---|
| Bronze (원본) | `lake/bronze/<날짜>/` | `bronze_uploads.jsonl`, `bronze_jobs.jsonl`, `bronze_events.jsonl`, `bronze_detections.jsonl` + manifest | `build_bronze` (김성섭) | 운영 DB 하루치(KST)를 그대로 JSONL로. 끝나지 않은 PENDING Job은 뺀다 |
| Silver (정제) | `lake/silver/<날짜>/` | `silver_inspection_events.parquet`, `silver_detections.parquet` + manifest | `build_silver` (김성섭) | Bronze를 정리해 Parquet로. `date_kst`를 미리 만든다. 검증 S1~S5 |
| Gold (Mart) | `lake/mart/<YYYYMMDD_HHMMSS>/` | `daily_inspection_summary`, `daily_defect_summary` (각각 `.parquet` + `.json`) | `build_mart` (김성섭·김도은) | Silver를 읽어 날짜·클래스별로 집계. 검증 V1~V9. 실행마다 `MartSnapshot` 1행 |

- 시간 기준: DB 저장은 UTC(`timestamptz`), 집계는 한국시간(KST, `Asia/Seoul`) 날짜.
- Silver가 없는 날짜는 0으로 채우고 `summary.missing_silver_days`에 남긴다.

---

## 5. Data Mart 설계

### 5-1. `daily_inspection_summary` — 날짜별 검사 현황

| 항목 | 내용 |
|---|---|
| 저장 단위 | 날짜(KST) 1일 = 1행 (검사가 없는 날도 0으로 1행) |
| 원본 | `InferenceEvent`, `InspectionJob` (Silver `silver_inspection_events`) |
| 사용 화면 | 대시보드 A-4 오늘 현황, A-5 날짜별 그래프 |

| 컬럼 | 뜻 | 자료형 | 원본 → 변환 |
|---|---|---|---|
| `date` | 집계 날짜 (KST) | date | `InferenceEvent.recorded_at` → KST 날짜 |
| `ok_count` | 정상 수 (KPI-02) | int | `decision = OK` 개수 |
| `ng_count` | 불량 수 (KPI-03) | int | `decision = NG` 개수 |
| `unknown_count` | 판정불가 수 (KPI-04) | int | `decision = UNKNOWN` 개수 |
| `total_count` | 전체 검사 수 (KPI-01) | int | 결과 개수 |
| `avg_inference_ms` | 평균 추론 시간 (KPI-06) | float, 없으면 NULL | `InspectionJob.durations_ms.inference` 평균 |

- 불량 판정률(KPI-05)은 저장하지 않고 화면에서 `ng ÷ (ok + ng)`로 계산한다.

### 5-2. `daily_defect_summary` — 날짜 + 불량 유형별 검출 수

| 항목 | 내용 |
|---|---|
| 저장 단위 | 날짜(KST) + 클래스 1개 = 1행 |
| 원본 | `DetectionResult`, `InferenceEvent` (Silver `silver_detections`) |
| 사용 화면 | 대시보드 A-6 불량 유형별 그래프 |

| 컬럼 | 뜻 | 자료형 | 원본 → 변환 |
|---|---|---|---|
| `date` | 집계 날짜 (KST) | date | 검출 → 결과로 연결해 `recorded_at` KST 날짜 |
| `class_id` | 클래스 번호 0~6 | int | 그대로 |
| `label` | 클래스 이름 | string | 그대로 |
| `detect_count` | 기준 통과 검출 수 (KPI-07) | int | `is_valid = True`만 개수 |

---

## 6. 16-4에서 바뀐 점 (DB 관점)

### 6-1. 누가, 언제, 무엇을

| 구분 | 내용 |
|---|---|
| 누가 | worker 안의 Celery Beat (`celery -A config worker -B ...`), 작업 이름 `kimchi.refresh_lakehouse` |
| 언제 | 60초마다 (`.env` `LAKEHOUSE_REFRESH_SEC`, 0이면 끔) |
| 읽기 ① | `kimchi_inferenceevent` — 오늘까지 30일(KST) **건수** |
| 읽기 ② | `kimchi_martsnapshot` — 최근 20행 중 기간이 같은 가장 최근 행 |
| 쓰기 | `kimchi_martsnapshot` 1행 — **새 결과가 있을 때만** |
| 파일 | `lake/bronze`·`silver`·`mart` (오늘은 덮어쓰기, 지난날은 없을 때만 만들기) |

### 6-2. 1분마다 도는데 행이 쌓이지 않는 이유

```mermaid
flowchart TD
    A["Beat 60초"] --> B["DB 건수 db_count<br>(오늘까지 30일)"]
    B --> C{"마지막 MartSnapshot의<br>source_count == db_count ?"}
    C -->|같다| D["건너뜀<br>로그 lakehouse_skipped"]
    C -->|다르다| E["지난날 Bronze·Silver: 없을 때만<br>오늘 Bronze·Silver: 덮어쓰기"]
    E --> F["build_mart → Gold 파일 + MartSnapshot 1행"]
    F --> G["로그 lakehouse_refreshed"]
```

- 계산식은 바꾸지 않았다. `bronze.py`·`silver.py`·`mart.py` 함수를 그대로 부른다.
- 실패하면 `lakehouse_failed` 로그만 남기고 검사 작업(`run_inspection`)에는 영향이 없다.

### 6-3. 대시보드가 숫자를 읽는 순서 (`GET /dashboard/stats/`)

1. 요청 기간이 "오늘까지 30일"이고, 그 기간의 최신 MartSnapshot이 **검증 통과**(`summary.passed = true`)이고, Gold 파일을 읽을 수 있으면 → **Gold**를 읽는다. 응답 `"source": "gold"`, `"gold": {snapshot_id, generated_at, source_count}`
2. 하나라도 아니면 → 예전처럼 운영 DB에서 바로 집계. 응답 `"source": "db"`, `"gold": null`
3. `?source=db`를 붙이면 일부러 DB로 읽는다 (비교용)
4. 화면은 30초마다 다시 불러오고, 위에 "Gold 기준 · 13:23:39 갱신 · 결과 129건"처럼 보여 준다

### 6-4. 12/31 시험 결과

| 스냅샷 | 시각 | Gold 결과 수 | 검증 | 비고 |
|---|---|---|---|---|
| 1 | Beat 시작(13:12:39) 직후 | 126 | PASS (720ms) | 첫 생성 |
| 2 | 샘플 검사 2건(13:21:46, 13:21:54) 뒤 | 128 | PASS (132ms) | |
| 3 | 13:23:39 (검사 13:23:03 뒤) | 129 | PASS | 대시보드 "오늘 15건" |

- 검사가 없는 동안에는 `lakehouse_skipped`만 찍히고 행이 늘지 않았다.

### 6-5. 그 밖에 16회차에서 DB와 닿는 곳 (구조 변경 없음)

| 기능 | 테이블 | 하는 일 |
|---|---|---|
| 카메라 사진 업로드 | `kimchi_uploadedimage` | 원래 업로드 API 사용, `folder_name = 'camera'` |
| Pi 신호등 `GET /api/jobs/` (이동윤, 12/30) | `kimchi_inspectionjob` (+ 결과) | 최근 10건 `id`·`status`·`decision` 읽기만 |
| Jetson 추론 | `kimchi_inferenceevent`, `kimchi_detectionresult` | 저장 방식은 PC 때와 같음 (worker가 저장) |

---

## 7. 검증 항목

### Silver (S1~S5)

| 번호 | 내용 |
|---|---|
| S1 | Bronze 결과 줄 수 = Silver 행 수 + 걸러낸 수 |
| S2 | Bronze 검출 줄 수 = Silver 행 수 + 걸러낸 수 |
| S3 | Silver 결과의 `event_id` 중복 수 = 0 |
| S4 | `date_kst`가 그 날짜가 아닌 행 수 = 0 |
| S5 | 속한 결과가 없는 Silver 검출 수 = 0 |

### Mart (V1~V9)

| 번호 | 내용 |
|---|---|
| V1 | 운영 DB 결과 건수 = Mart `total_count` 합계 |
| V2 | 운영 DB 결과 건수 = Silver 건수 |
| V3 | 운영 DB 기준 통과 검출 수 = Mart `detect_count` 합계 |
| V4 | 모든 행에서 ok + ng + unknown = total |
| V5 | 날짜 행 수 = 기간 일수 (빈 날 0으로 채움) |
| V6 | SUCCESS인데 결과 없는 Job + SUCCESS 아닌데 결과 있는 Job = 0 |
| V7 | 저장한 Parquet를 다시 읽은 합계 = 집계 합계 |
| V8 | 운영 DB로 센 값 = Silver로 센 값 (날짜별 판정 수, 클래스별 검출 수) |
| V9 | 운영 DB 평균 추론 시간 = Silver 평균 추론 시간 (0.1ms 이내) |

- V8·V9가 통과해야 "화면 숫자(DB) = Mart 파일 숫자(Gold)"라고 말할 수 있다. 그래서 대시보드는 `passed = true`인 Gold만 읽는다.

---

## 8. 직접 확인하는 방법 (K8s)

```bash
k() { minikube -p kimchi-k8s kubectl -- --context=kimchi-k8s "$@"; }

# ① 최근 스냅샷 5개
k -n kimchi exec deploy/db -- sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "
SELECT id, generated_at, source_count,
       summary->>'"'"'passed'"'"' AS passed,
       summary->'"'"'period'"'"' AS period
FROM kimchi_martsnapshot ORDER BY id DESC LIMIT 5;"'

# ② Beat 로그 (refreshed / skipped / failed)
k -n kimchi logs deploy/worker --since=10m | grep lakehouse_

# ③ Gold 파일 폴더 (worker 작업 폴더 기준 상대 경로)
k -n kimchi exec deploy/worker -- sh -c 'ls -1 lake/mart | tail -3'

# ④ 대시보드 API가 어디서 읽었는지 (브라우저 로그인 상태에서)
#    http://localhost:18000/dashboard/stats/  → "source": "gold" 인지
```

---

## 9. 한계와 다음에 할 일

| 한계 | 왜 문제인가 | 다음에 할 일 |
|---|---|---|
| 건수로만 새 결과를 판단 | 건수는 같은데 내용만 바뀌면(행 수정) 못 알아챔. 지금은 결과 수정 기능이 없어 괜찮음 | `max(recorded_at)`도 같이 비교 |
| Beat는 worker 1개일 때만 안전 | worker를 2개로 늘리면 Beat도 2개 → 같은 시각에 MartSnapshot 2행 | Beat를 별도 Deployment 1개로 분리 |
| 행·폴더가 계속 쌓임 | 검사마다 1행 + `lake/mart/` 폴더 1개, 지우는 기능 없음 | 오래된 스냅샷·폴더 정리 작업 추가 |
| `08-worker.yaml` 다시 apply 주의 | `set env`로 넣은 Jetson 주소·이미지가 처음 값으로 돌아감 | 명령만 바꿀 땐 `k patch` |

---

## 10. 참고 문서·코드

| 구분 | 위치 |
|---|---|
| ERD 원문 (데이터 정의 · 개념 · 논리 · Mart) | `docs/최종산출물/02_ERD.md`, `docs/작업문서/05_논리ERD_DataMart설계서.md` |
| 테이블 명세 (PostgreSQL 자료형·제약) | `docs/최종산출물/03_테이블명세서.md` |
| API (`/dashboard/stats/` 응답) | `docs/최종산출물/04_API명세서.md` API-09 |
| 16-4 결과 | `docs/최종산출물/11_EdgeAI및장비연동보고서.md` 4-4 |
| 코드 | `drf/kimchi/lakehouse.py` (`refresh_lakehouse`, `read_gold`), `tasks.py` (`refresh_lakehouse_task`), `views.py` (`dashboard_stats`), `bronze.py`·`silver.py`·`mart.py`, `config/settings.py` (`CELERY_BEAT_SCHEDULE`) |
