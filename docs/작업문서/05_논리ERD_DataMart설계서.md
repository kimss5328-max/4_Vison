# Step 5. 논리적 ERD · Data Mart 설계서

테이블별 컬럼, PK·FK, 관계(1:N 등)를 정하고, 통계용 Data Mart도 함께 설계한다. 기준 문서: `02_데이터정의서.md`(컬럼), `03_KPI정의서.md`(Mart), `04_개념ERD.md`(엔티티) 자료형은 이 단계에서는 일반 이름(string, int, float, bool, datetime, json, uuid)으로 적고, 실제 PostgreSQL 자료형은 Step 6에서 정한다.

## 5-1. 논리 ERD

```mermaid
erDiagram
    %% [12/10 Device 삭제] DEVICE ||--o{ UPLOADED_IMAGE : uploads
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
    %% [12/10 Device 삭제] DEVICE { device_id PK, device_code UK, device_type }
    UPLOADED_IMAGE {
        int image_id PK
        int user_id FK
        string folder_name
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
        string status
        json durations_ms "NULL 허용"
        datetime created_at
    }
    INFERENCE_EVENT {
        int result_id PK
        string event_id UK
        uuid job_id FK "UNIQUE"
        int model_id FK
        string decision
        float threshold
        datetime recorded_at
    }
    DETECTION_RESULT {
        int id PK
        int inference_event_id FK
        int class_id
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

- PK: 기본키 / FK: 외래키 / UK: 고유값
- NULL 허용 컬럼은 `durations_ms` 하나뿐이다. 나머지는 모두 필수다.
- ~~DEVICE는 UPLOADED_IMAGE와 1:N으로 연결된다 (2026-12-07)~~ → **12/10 DEVICE 삭제**, UPLOADED_IMAGE의 `device_id`도 삭제 (migration 0010). ERD에는 `%%` 주석으로만 남겼다.
- 삭제 규칙 (12/10): USER·UPLOADED_IMAGE·AI_MODEL은 검사 기록이 있으면 지울 수 없다(PROTECT). INSPECTION_JOB → INFERENCE_EVENT → DETECTION_RESULT는 한 세트라 같이 지워진다(CASCADE).
- MART_SNAPSHOT도 연결선이 없는 독립 테이블이다. Mart를 만들 때마다 실행 기록과 검증 결과를 1줄 남긴다 (5-4, Step 7 7-2).

## 5-2. 테이블 관계

| 관계                               | 유형     | 이유                                                          |
| -------------------------------- | ------ | ----------------------------------------------------------- |
| User → UploadedImage             | 1:N    | 한 사용자가 이미지를 여러 장 올린다                                        |
| User → InspectionJob             | 1:N    | 한 사용자가 검사를 여러 번 요청한다                                        |
| UploadedImage → InspectionJob    | 1:N    | 같은 이미지를 여러 번 검사할 수 있다 (재검사)                                 |
| InspectionJob → InferenceEvent   | 1:0..1 | 요청이 성공하면 결과 1건, FAILED면 결과 없음. `job_id` UNIQUE로 1건 넘지 않게 막음 |
| AIModel → InferenceEvent         | 1:N    | 한 모델로 여러 번 추론한다                                             |
| InferenceEvent → DetectionResult | 1:N    | 검사 결과 1건에 이물이 0~N개 검출된다                                     |
| ~~Device → UploadedImage~~       | ~~1:N~~ | 12/10 Device 삭제                                              |

## 5-3. Lakehouse 구성 (원본·정제 적재 계층)

운영 DB에서 발생한 검사·추론·검출 이력을 보관하고 Data Mart 집계에 공급하는 기반 계층이다.

| **항목** | **정의**                                                                                           |
| ------ | ------------------------------------------------------------------------------------------------ |
| 계층 역할  | 검사 요청, 추론 결과, 검출 상세 데이터를 표준 스키마로 적재·보관하여 Mart 집계의 원천 제공                                          |
| 핵심 엔티티 | `UploadedImage`, `InspectionJob`, `InferenceEvent`, `DetectionResult` (Bronze 파일 4개)                                             |
| 기준 시간대 | 저장은 UTC(`TIMESTAMPTZ`), Mart 집계 시 한국시간(`KST`, `Asia/Seoul`)으로 변환                                 |
| 저장 형식  | Parquet + JSON (교과 13 방식), 위치 `drf/lake/` (GitHub에 올리지 않음)                                       |
| 현재 상태  | ✅ **Bronze·Silver 구현** (12/10, 김성섭, `feature/drf-setup` df0ea9b). Bronze = 운영 DB 하루치를 그대로 JSONL로(`build_bronze`, 파일 4개), Silver = Bronze를 정리해 Parquet로(`build_silver`, 파일 2개, 검증 S1~S5). ✅ **12/10부터 Mart는 Silver를 읽는다** (55cd50c). 실행 순서 `build_bronze` → `build_silver` → `build_mart`. 12/14 큰 데이터에서도 메모리를 덜 쓰게 Bronze 쓰기·Silver 검증을 고쳤다 (결과 같음) |
| 후속 연결  | Lakehouse 데이터를 일자(KST)·클래스 단위로 집계하여 5-4 Data Mart(2종)에 적재                                        |

## 5-4. Data Mart 설계서 (집계·조회 계층)

공통 생성 방식

- 화면: 관리자 통계 API(`dashboard_stats`)가 요청할 때마다 **운영 DB**에서 집계한다 (저장 안 함).
- 파일: `python manage.py build_mart [--start --end]`(기본 최근 7일, 최대 366일 — 12/14)로 **Silver Parquet**를 읽어 집계해 `drf/lake/mart/<YYYYMMDD_HHMMSS>/`에 저장하고, 실행 기록을 `MartSnapshot`에 남긴다 (12/10 운영 DB → Silver). Silver가 없는 날짜는 0으로 채우고 `summary.missing_silver_days`에 남긴다.
- 두 경로의 숫자가 같은지는 검증 **V8**(날짜별 판정 수·클래스별 검출 수)·**V9**(평균 추론 시간)가 확인한다 → 화면 숫자 = Mart 파일 숫자 (12/10, Step 7 7-2).

### 1) `daily_inspection_summary` — 날짜별 제품 검사 현황

- 오늘의 검사 현황(A-4)은 오늘 날짜 행 기준으로 활용하며, 불량 판정률은 화면에서 계산한다.

|**항목**|**정의**|
|---|---|
|Mart 이름|`daily_inspection_summary`|
|목적|오늘의 검사 현황(A-4), 날짜별 제품 검사 현황 그래프(A-5)|
|원본 테이블|`InferenceEvent`, `InspectionJob`|
|저장 단위 (한 줄)|날짜(KST) 1일 (검사가 없는 날도 0으로 1줄)|
|집계 기준|`recorded_at`의 한국시간 날짜|
|집계 대상|OK·NG·UNKNOWN 건수, 전체 건수, 평균 추론 시간 (`inference` 값)|
|생성 방식|관리자 통계 API 요청 시 집계 + `build_mart` 명령으로 파일 저장|
|저장 형식|`daily_inspection_summary.parquet` + `.json`|
|사용 화면|A-4, A-5|
|검증 기준|같은 기간의 `InferenceEvent` 건수 = `total_count` 합계 (Step 7 V1), 운영 DB 건수 = Silver 건수 (V2, 12/10 활성), 운영 DB로 센 값 = Silver로 센 값 (V8·V9, 12/10)|

### 2) `daily_defect_summary` — 날짜 + 불량 유형별 검출 현황

|**항목**|**정의**|
|---|---|
|Mart 이름|`daily_defect_summary`|
|목적|불량 유형별 검출 현황 그래프(A-6)|
|원본 테이블|`DetectionResult`, `InferenceEvent`|
|저장 단위 (한 줄)|날짜(KST) + 클래스 1개|
|집계 기준|날짜(KST), `class_id` (0~6)|
|집계 대상|`is_valid = True`인 검출 수|
|생성 방식|관리자 통계 API 요청 시 집계 + `build_mart` 명령으로 파일 저장|
|저장 형식|`daily_defect_summary.parquet` + `.json`|
|사용 화면|A-6|
|검증 기준|같은 기간의 `is_valid = True`인 `DetectionResult` 건수 = `detect_count` 합계 (Step 7 V3), 클래스별 검출 수 운영 DB = Silver (V8, 12/10)|

## 5-5. Mart 컬럼 명세

### `daily_inspection_summary`

|**컬럼명**|**역할**|**자료형**|
|---|---|---|
|date|집계 날짜 (KST)|date|
|ok_count|정상 수 (KPI-02)|int|
|ng_count|불량 수 (KPI-03)|int|
|unknown_count|판정불가 수 (KPI-04)|int|
|total_count|전체 검사 수 (KPI-01)|int|
|avg_inference_ms|평균 추론 시간 (KPI-06)|float, 결과 없으면 NULL|

- 불량 판정률(KPI-05)은 저장하지 않고 화면에서 `ng_count ÷ (ok_count + ng_count)`로 계산한다.

### `daily_defect_summary`

|**컬럼명**|**역할**|**자료형**|
|---|---|---|
|date|집계 날짜 (KST)|date|
|class_id|클래스 번호 0~6|int|
|label|클래스 이름|string|
|detect_count|기준 통과 검출 수 (KPI-07)|int|

## 5-6. Lakehouse → Mart 매핑 (Source-to-Target)

12/10부터 Mart 원본은 Silver 파일 2개다: 결과 = `silver_inspection_events.parquet`, 검출 = `silver_detections.parquet` (`lake/silver/<날짜>/`). 날짜는 Silver가 미리 만든 `date_kst`를 쓴다. 아래 표의 원본 이름은 Silver가 가져온 운영 DB 컬럼 기준이다.

### `daily_inspection_summary`

|**Lakehouse 원본**|**변환 규칙**|**Mart 컬럼**|
|---|---|---|
|`InferenceEvent.recorded_at`|한국시간 기준 날짜만 추출|`date`|
|`InferenceEvent.decision`|`OK` 개수|`ok_count`|
|`InferenceEvent.decision`|`NG` 개수|`ng_count`|
|`InferenceEvent.decision`|`UNKNOWN` 개수|`unknown_count`|
|`InferenceEvent.id`|전체 개수|`total_count`|
|`InspectionJob.durations_ms.inference`|결과가 있는 Job(`job_id`로 연결)의 평균|`avg_inference_ms`|

### `daily_defect_summary`

|**Lakehouse 원본**|**변환 규칙**|**Mart 컬럼**|
|---|---|---|
|`InferenceEvent.recorded_at`|`DetectionResult` → `InferenceEvent`로 연결해 KST 날짜 추출|`date`|
|`DetectionResult.class_id`|원본 값 유지|`class_id`|
|`DetectionResult.label`|원본 값 유지|`label`|
|`DetectionResult.id`|`is_valid = True`만 골라서 개수|`detect_count`|

**김도은** | `daily_inspection_summary`·`daily_defect_summary` 2종 기준으로 `Lakehouse → Mart` 순서(5-1~5-6) 정리

**김도은** | InferenceFeedback 삭제, MART_SNAPSHOT 추가, Mart 저장 형식(Parquet + JSON, `drf/lake/mart/`)·생성 방식(`build_mart`) 확정, 검증 기준에 Step 7 V1·V3 연결 (12/7)

김성섭 | 5-1 논리 ERD Device 테이블 추가 및 5-2 테이블 관계 추가

### 수정 내역

| 번호 | 수정 위치 | 수정 내용 | 수정 이유 | 수정일 | 작성자 |
| --- | --- | --- | --- | --- | --- |
| 1 | 제목 | 제목 앞 오타(`ㅗ`) 삭제 | 오타 | 2026-12-07 | 김성섭 |
| 2 | 5-1 DEVICE | 두 줄로 적힌 `device_code`(int, string)를 `string device_code UK` 한 줄로 정리 | 중복 표기. 실제 자료형은 VARCHAR(50), 중복 불가 | 2026-12-07 | 김성섭 |
| 3 | 5-1 UPLOADED_IMAGE | `device_id FK` 자료형 string → int | DEVICE의 PK(int)를 가리키는 FK | 2026-12-07 | 김성섭 |
| 4 | 5-1 INSPECTION_JOB | `requset_id` → `request_id` | 오타 | 2026-12-07 | 김성섭 |
| 5 | 5-1 INFERENCE_EVENT | 두 줄로 적힌 `model_id FK`를 한 줄로 정리 | 중복 표기 | 2026-12-07 | 김성섭 |
| 6 | 5-1 설명 | "DEVICE는 연결선이 없는 독립 테이블" → "UPLOADED_IMAGE와 1:N으로 연결" | Device ↔ UploadedImage 연결 추가에 맞춤 | 2026-12-07 | 김성섭 |
| 7 | 5-3 Lakehouse 구성 | 현재 상태 "Bronze·Silver 보류" → 구현됨(`build_bronze`·`build_silver`), Mart는 아직 운영 DB를 읽는다고 명시. 핵심 엔티티에 `UploadedImage` 추가 | 12/10 `feature/drf-setup` df0ea9b (김성섭) 반영 | 2026-12-10 | 권지현 |
| 8 | 5-1 논리 ERD, 5-2 | DEVICE 엔티티·`device_id`·관계선을 `%%` 주석·취소선으로, 삭제 규칙(PROTECT·CASCADE) 설명 추가 | 12/10 Device 삭제·PROTECT (2e0838f, migration 0010) | 2026-12-14 | 권지현 |
| 9 | 5-3, 5-4, 5-6 | Mart가 Silver를 읽음, 실행 순서, V2 활성·V8·V9 검증, `missing_silver_days`, `build_mart` 최대 366일, Silver 파일 이름·`date_kst` | 12/10 코드 (55cd50c, 김성섭) + 12/14 (e6e5cea 366일, 7cdf03f·93d431b·2267a87 성능) | 2026-12-14 | 권지현 |
