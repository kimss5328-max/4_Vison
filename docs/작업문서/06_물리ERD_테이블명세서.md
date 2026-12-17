# Step 6. 물리적 ERD · 테이블 명세서

실제 PostgreSQL에 만들 자료형, 길이, 제약조건을 정한다. 기준 문서: `02_데이터정의서.md`, `05_논리ERD_DataMart설계서.md`

공통 기준

- 테이블명은 Django 기본 규칙 `앱이름_모델이름` (kimchi 앱 기준).
- 자동 증가 id는 Django 기본값 BigAutoField → BIGINT.
- 시간은 모두 TIMESTAMP WITH TIME ZONE이고 DB에는 **UTC로 저장**한다. Django `TIME_ZONE = "Asia/Seoul"`, `USE_TZ = True`라 화면 표시와 집계 날짜는 한국시간(Asia/Seoul)으로 바꿔서 쓴다. DBeaver 등에서 볼 때는 세션 시간대를 Asia/Seoul로 맞추면 한국시간으로 보인다.
- 허용값(choices)이 있는 컬럼은 CHECK 제약을 같이 건다. Django `choices`만으로는 DB에 CHECK가 생기지 않으므로 `CheckConstraint`를 추가한다.
- User는 `AbstractBaseUser`를 상속한 커스텀 모델이다(`AUTH_USER_MODEL = "kimchi.User"`, **첫 migrate 전에 설정**). 아래 표의 5개 컬럼만 만든다. Django 기본 User의 email, is_staff, last_login 등은 만들지 않는다. `/admin/` 로그인에 필요한 is_staff는 DB 컬럼 없이 is_director 값으로 대신한다.
- 기본값(status = 'PENDING', id = uuid4, 저장 시각 등)은 DB가 아니라 Django가 넣는다. 그래서 DB와 DBeaver의 Default 칸에는 보이지 않는다.
- FK 삭제 규칙 (12/10, migration 0010): 사용자·이미지·AI 모델을 가리키는 FK는 **PROTECT**(검사 기록이 있으면 삭제 불가), 검사 요청 → 결과 → 검출 이물은 **CASCADE**(한 세트로 같이 삭제). 아래 표 설명 칸에 적었다.
- 12/10 `kimchi_device` 표와 `kimchi_uploadedimage.device_id`를 삭제했다 (migration 0010). 아래에는 취소선으로 남긴다. 테이블 8개 → **7개**.

## 6-1. 테이블 명세서

### kimchi_user — 사용자 1명

| 컬럼명         | PostgreSQL 자료형 | 길이  | 키   | NULL | 기본값   | 설명         |
| ----------- | -------------- | --- | --- | ---- | ----- | ---------- |
| id          | BIGINT         |     | PK  | 불가   | 자동 증가 | 사용자 식별     |
| username    | VARCHAR        | 150 | UK  | 불가   |       | 아이디        |
| password    | VARCHAR        | 255 |     | 불가   |       | 암호화된 비밀번호  |
| is_director | BOOLEAN        |     |     | 불가   | FALSE | True = 관리자 |
| date_joined | TIMESTAMPTZ    |     |     | 불가   | 저장 시각 | 가입일        |

### kimchi_uploadedimage — 업로드 이미지 1장

| 컬럼명           | PostgreSQL 자료형 | 길이  | 키                               | NULL | 기본값   | 설명                                                    |
| ------------- | -------------- | --- | ------------------------------- | ---- | ----- | ----------------------------------------------------- |
| id            | BIGINT         |     | PK                              | 불가   | 자동 증가 | 이미지 식별                                                |
| ~~device_id~~ | ~~BIGINT~~     |     | ~~FK → kimchi_device.id~~       | —    |       | 12/10 삭제 (Device 삭제)                                    |
| user_id       | BIGINT         |     | FK → kimchi_user.id             | 불가   |       | 올린 사용자 (PROTECT, 12/10)                                 |
| folder_name   | VARCHAR        | 255 |                                 | 불가   |       | 작업자가 선택한 폴더 이름                                        |
| original_name | VARCHAR        | 255 |                                 | 불가   |       | 원본 파일명                                                |
| file_path     | VARCHAR        | 255 |                                 | 불가   |       | media 기준 저장 경로 (Django FileField 기본 길이 100이라 255로 지정) |
| uploaded_at   | TIMESTAMPTZ    |     |                                 | 불가   | 저장 시각 | 업로드 시간                                                |

### kimchi_aimodel — AI 모델 1개

| 컬럼명       | PostgreSQL 자료형 | 길이  | 키   | NULL | 기본값      | 설명                |
| --------- | -------------- | --- | --- | ---- | -------- | ----------------- |
| id        | BIGINT         |     | PK  | 불가   | 자동 증가    | 모델 식별             |
| model_key | VARCHAR        | 50  |     | 불가   |          | 예: kimchi_yolo_v4_1s (서비스 모델). `kimchi_yolo_v1`(더미)도 기록 보존용으로 남아 있음 |
| version   | VARCHAR        | 20  |     | 불가   |          | 예: v1.0           |
| status    | VARCHAR        | 8   |     | 불가   | 'ACTIVE' | ACTIVE, INACTIVE. ACTIVE는 서비스 모델 하나만, `kimchi_yolo_v1`은 12/10 INACTIVE (migration 0011) |

### ~~kimchi_device — 검사 장치 1대~~ (12/10 삭제, migration 0010)

| 컬럼명           | PostgreSQL 자료형 | 길이  | 키   | NULL | 기본값   | 설명         |
| ------------- | -------------- | --- | --- | ---- | ----- | ---------- |
| ~~id~~        | ~~BIGINT~~     |     | ~~PK~~ | —  |       | ~~장치 식별~~  |
| ~~device_code~~ | ~~VARCHAR~~  | ~~50~~ |  | —    |       | ~~예: PC-01~~ |
| ~~device_type~~ | ~~VARCHAR~~  | ~~6~~ |   | —    |       | ~~PC, CAMERA~~ |
| ~~device_status~~ | ~~BOOLEAN~~ |    |     | —    |       | ~~장치가 켜져 있는지~~ |

### kimchi_inspectionjob — 검사 요청 1회

| 컬럼명          | PostgreSQL 자료형 | 길이  | 키                                  | NULL | 기본값         | 설명                                                 |
| ------------ | -------------- | --- | ---------------------------------- | ---- | ----------- | -------------------------------------------------- |
| id           | UUID           |     | PK                                 | 불가   | uuid4 자동 생성 | 검사 요청 식별                                           |
| request_id   | VARCHAR        | 64  | UK                                 | 불가   |             | 중복 클릭 방지용 요청 키                                     |
| user_id      | BIGINT         |     | FK → kimchi_user.id                | 불가   |             | 요청 사용자 (PROTECT, 12/10)                             |
| image_id     | BIGINT         |     | FK → kimchi_uploadedimage.id       | 불가   |             | 검사 이미지 (PROTECT, 12/10)                             |
| status       | VARCHAR        | 7   |                                    | 불가   | 'PENDING'   | PENDING(대기열), RUNNING(worker 처리 중, 12/16 migration 0012), SUCCESS, FAILED |
| durations_ms | JSONB          |     |                                    | 허용   |             | ms. 12/16부터 예: {"queue_wait": 75.9, "ai_http": 264.8, "inference": 149.2, "save": 10.1, "total": 297.9} (`queue_wait`·`save` 추가) |
| created_at   | TIMESTAMPTZ    |     |                                    | 불가   | 저장 시각       | 요청 시간                                              |

### kimchi_inferenceevent — 검사 결과 1건

| 컬럼명         | PostgreSQL 자료형   | 길이  | 키                                    | NULL | 기본값   | 설명                   |
| ----------- | ---------------- | --- | ------------------------------------ | ---- | ----- | -------------------- |
| id          | BIGINT           |     | PK                                   | 불가   | 자동 증가 | 결과 식별                |
| event_id    | VARCHAR          | 64  | UK                                   | 불가   |       | 결과 키 (중복 저장 방지)      |
| job_id      | UUID             |     | FK → kimchi_inspectionjob.id, UK     | 불가   |       | 검사 요청 (요청 1건당 결과 1건, CASCADE) |
| model_id    | BIGINT           |     | FK → kimchi_aimodel.id               | 불가   |       | 사용한 모델 (PROTECT, 12/10) |
| decision    | VARCHAR          | 7   |                                      | 불가   |       | OK, NG, UNKNOWN      |
| threshold   | DOUBLE PRECISION |     |                                      | 불가   |       | 판정에 쓴 신뢰도 기준 (0~1)   |
| recorded_at | TIMESTAMPTZ      |     |                                      | 불가   | 저장 시각 | 기록 시간                |

### kimchi_detectionresult — 검출 이물 1개

| 컬럼명                | PostgreSQL 자료형   | 길이  | 키                                             | NULL | 기본값   | 설명                           |
| ------------------ | ---------------- | --- | --------------------------------------------- | ---- | ----- | ---------------------------- |
| id                 | BIGINT           |     | PK                                            | 불가   | 자동 증가 | 검출 식별                        |
| inference_event_id | BIGINT           |     | FK → kimchi_inferenceevent.id                 | 불가   |       | 검사 결과 (CASCADE)              |
| class_id           | SMALLINT         |     |                                               | 불가   |       | 0~6                          |
| label              | VARCHAR          | 50  |                                               | 불가   |       | 클래스 이름                       |
| confidence         | DOUBLE PRECISION |     |                                               | 불가   |       | 0~1                          |
| box                | JSONB            |     |                                               | 불가   |       | [x1, y1, x2, y2], px         |
| is_valid           | BOOLEAN          |     |                                               | 불가   |       | confidence ≥ threshold면 TRUE |

### kimchi_martsnapshot — Mart 집계 실행 기록 1회

`python manage.py build_mart`를 실행할 때마다 1줄 저장한다. 다른 테이블과 FK로 연결하지 않는다 (집계 결과는 파일, 이 테이블은 실행 기록).

| 컬럼명          | PostgreSQL 자료형 | 길이  | 키   | NULL | 기본값   | 설명                                                  |
| ------------ | -------------- | --- | --- | ---- | ----- | --------------------------------------------------- |
| id           | BIGINT         |     | PK  | 불가   | 자동 증가 | 집계 실행 식별                                            |
| generated_at | TIMESTAMPTZ    |     |     | 불가   | 저장 시각 | 집계 실행 시각                                            |
| source_count | INTEGER        |     |     | 불가   |       | 집계에 쓴 원본 InferenceEvent 건수 (기간 안)                   |
| output_dir   | VARCHAR        | 255 |     | 불가   |       | Mart 파일 폴더 (drf 기준). 예: `lake/mart/20261207_120008` |
| summary      | JSONB          |     |     | 불가   |       | 기간, 원본(`silver`), Silver 없는 날짜, Mart별 행 수·합계, 검증 V1~V9 결과, 통과 여부 (12/10) |

summary 예시

```json
{
  "period": {"start": "2026-12-01", "end": "2026-12-07"},
  "source": "silver",
  "missing_silver_days": [],
  "marts": {
    "daily_inspection_summary": {"rows": 7, "total_count": 3},
    "daily_defect_summary": {"rows": 2, "detect_count": 6}
  },
  "checks": [
    {"id": "V1", "name": "운영 DB 결과 건수 = Mart total_count 합계", "expected": 3, "actual": 3, "result": "PASS"},
    {"id": "V2", "name": "운영 DB 결과 건수 = Silver 건수", "expected": 3, "actual": 3, "result": "PASS"},
    {"id": "V8", "name": "운영 DB로 센 값 = Silver로 센 값 (날짜별 판정 수, 클래스별 검출 수가 다른 행 수)", "expected": 0, "actual": 0, "result": "PASS"}
  ],
  "passed": true
}
```

> 12/10 (55cd50c): Mart가 Silver를 읽게 바뀌어 `source`가 `"silver"`, V2가 SKIP → 실제 비교로 바뀌었고 V8·V9가 추가됐다 (예시는 V1·V2·V8만 적음, 실제는 V1~V9). Silver가 없는 날짜는 `missing_silver_days`에 남는다 (07 7-2).

## 6-2. 제약조건 · 인덱스

| 종류     | 테이블                    | 대상 컬럼                   | 규칙                            | 목적                                   |
| ------ | ---------------------- | ----------------------- | ----------------------------- | ------------------------------------ |
| UNIQUE | kimchi_user            | username                | 같은 값 중복 불가                    | 같은 아이디 가입 거부 (REQ-AUTH-01)           |
| UNIQUE | kimchi_inspectionjob   | request_id              | 같은 값 중복 불가                    | 추론 버튼 중복 클릭 방지 (REQ-INS-02)          |
| UNIQUE | kimchi_inferenceevent  | event_id                | 같은 값 중복 불가                    | 같은 결과 중복 저장 방지                       |
| UNIQUE | kimchi_inferenceevent  | job_id                  | 같은 값 중복 불가                    | 요청 1건에 결과 1건만                        |
| UNIQUE | kimchi_aimodel         | model_key               | 같은 값 중복 불가                    | 모델 구분                                |
| ~~UNIQUE~~ | ~~kimchi_device~~  | ~~device_code~~         | 12/10 삭제                     |                                      |
| CHECK  | kimchi_inspectionjob   | status                  | PENDING, RUNNING, SUCCESS, FAILED 중 하나 (12/16 0012) | 상태값 표준화                              |
| CHECK  | kimchi_inferenceevent  | decision                | OK, NG, UNKNOWN 중 하나          | 판정값 표준화                              |
| CHECK  | kimchi_inferenceevent  | threshold               | 0 이상 1 이하                     | 잘못된 기준값 방지                           |
| CHECK  | kimchi_detectionresult | confidence              | 0 이상 1 이하                     | 잘못된 신뢰도 방지                           |
| CHECK  | kimchi_detectionresult | class_id                | 0 이상 6 이하                     | 없는 클래스 방지                            |
| CHECK  | kimchi_aimodel         | status                  | ACTIVE, INACTIVE 중 하나         | 상태값 표준화                              |
| ~~CHECK~~ | ~~kimchi_device~~   | ~~device_type~~         | 12/10 삭제                     |                                      |
| CHECK  | kimchi_martsnapshot    | source_count            | 0 이상                          | 잘못된 건수 방지                            |
| INDEX  | kimchi_inferenceevent  | recorded_at             |                               | 날짜별 조회 속도 (daily_inspection_summary) |
| INDEX  | kimchi_inferenceevent  | (decision, recorded_at) |                               | 판정별 기간 조회                            |
| INDEX  | kimchi_detectionresult | (class_id, is_valid)    |                               | 불량 유형별 집계 (daily_defect_summary)     |
| INDEX  | kimchi_martsnapshot    | generated_at            |                               | 가장 최근 집계 찾기                          |

FK 컬럼에는 Django가 인덱스를 자동으로 만든다. (12/10 `kimchi_uploadedimage.device_id`와 그 인덱스, `kimchi_device`의 UNIQUE·CHECK는 표와 함께 삭제)

## 6-3. 물리 ERD

설계 기준 물리 ERD다. 테이블 **7개, FK 6개** (12/10 `kimchi_device`와 `kimchi_uploadedimage.device_id` 삭제, ERD에는 `%%` 주석으로 남김). (kimchi_martsnapshot은 집계 실행 기록이라 FK 없이 따로 있다)


```mermaid
erDiagram
    KIMCHI_USER ||--o{ KIMCHI_UPLOADEDIMAGE : uploads
    %% [12/10 Device 삭제] KIMCHI_DEVICE ||--o{ KIMCHI_UPLOADEDIMAGE : uploads
    KIMCHI_USER ||--o{ KIMCHI_INSPECTIONJOB : requests
    KIMCHI_UPLOADEDIMAGE ||--o{ KIMCHI_INSPECTIONJOB : "inspected by"
    KIMCHI_INSPECTIONJOB ||--o| KIMCHI_INFERENCEEVENT : result
    KIMCHI_AIMODEL ||--o{ KIMCHI_INFERENCEEVENT : predicts
    KIMCHI_INFERENCEEVENT ||--o{ KIMCHI_DETECTIONRESULT : has

    KIMCHI_USER {
        bigint id PK
        varchar username UK "150"
        varchar password "255"
        boolean is_director "default false"
        timestamptz date_joined
    }
    KIMCHI_UPLOADEDIMAGE {
        bigint id PK
        bigint user_id FK
        varchar folder_name "255"
        varchar original_name "255"
        varchar file_path "255"
        timestamptz uploaded_at
    }
    KIMCHI_AIMODEL {
        bigint id PK
        varchar model_key UK "50"
        varchar version "20"
        varchar status "8"
    }
    %% [12/10 Device 삭제] KIMCHI_DEVICE { id PK, device_code UK, device_type, device_status }
    KIMCHI_INSPECTIONJOB {
        uuid id PK
        varchar request_id UK "64"
        bigint user_id FK
        bigint image_id FK
        varchar status "7"
        jsonb durations_ms "NULL"
        timestamptz created_at
    }
    KIMCHI_INFERENCEEVENT {
        bigint id PK
        varchar event_id UK "64"
        uuid job_id FK "UNIQUE"
        bigint model_id FK
        varchar decision "7"
        double_precision threshold
        timestamptz recorded_at
    }
    KIMCHI_DETECTIONRESULT {
        bigint id PK
        bigint inference_event_id FK
        smallint class_id
        varchar label "50"
        double_precision confidence
        jsonb box
        boolean is_valid
    }
    KIMCHI_MARTSNAPSHOT {
        bigint id PK
        timestamptz generated_at
        integer source_count
        varchar output_dir "255"
        jsonb summary
    }
```

ERD : [lucidchart_4조_김치이물검출라벨링테이블](https://lucid.app/lucidchart/ff4814ba-4375-4fbb-8fd9-44758eed261a/edit?viewport_loc=-46%2C-58%2C2777%2C1663%2C0_0&invitationId=inv_2e652d17-8eba-4706-b091-2b4bca5926d0)

김도은 | `06_물리ERD_테이블명세서.md` User 설명을 AbstractBaseUser 5컬럼 기준으로 수정, 6-1·6-2·6-3에서 `InferenceFeedback` 삭제

김도은 | `06_물리ERD_테이블명세서.md` 6-1·6-2·6-3에 `kimchi_martsnapshot` 추가 (테이블 8개, CHECK·INDEX 각 1개, migration 0005)

김성섭 | 6-1 테이블 명세서 kimchi_device 관계 추가 및 device_status 컬럼 추가, uploaded_image device_id FK 추가

김성섭 | 6-2 물리 ERD kimchi_device 테이블 관계 추가

### 수정 내역

| 번호 | 수정 위치 | 수정 내용 | 수정 이유 | 수정일 | 작성자 |
| --- | --- | --- | --- | --- | --- |
| 1 | 6-1 kimchi_device | 표 위 오타(`h`) 삭제, `device_status` 자료형 `boolean`·길이 1 → `BOOLEAN`, 길이 없음 | 오타. BOOLEAN은 길이를 적지 않음 | 2026-12-07 | 김성섭 |
| 2 | 6-1 kimchi_detectionresult | 테이블명 `kimchi_idetectionresult` → `kimchi_detectionresult` | 오타 | 2026-12-07 | 김성섭 |
| 3 | 6-1 PK | `kimchi_user.user_id`, `kimchi_uploadedimage.image_id`, `kimchi_aimodel.model_id` PK 이름 → `id` | Django 기본 PK 컬럼 이름은 `id`. 6-3 물리 ERD와 맞춤 | 2026-12-07 | 김성섭 |
| 4 | 6-1 FK 대상 | FK가 가리키는 컬럼을 모두 `.id`로 변경 (user, uploadedimage, device, inspectionjob, aimodel, inferenceevent) | PK 이름 변경(3번)에 맞춤 | 2026-12-07 | 김성섭 |
| 5 | 6-1 kimchi_uploadedimage | `device_id` 자료형 `bigint` → `BIGINT`, 설명 "이미지를 찍은 장치" | 표기 통일 | 2026-12-07 | 김성섭 |
| 6 | 6-2 | `device_id` FK 인덱스 자동 생성, `device_status` CHECK 불필요 설명 추가 | Device 연결 추가 반영 | 2026-12-07 | 김성섭 |
| 7 | 6-3 물리 ERD | KIMCHI_UPLOADEDIMAGE에 `device_id FK`, KIMCHI_DEVICE에 `device_status` 추가, FK 6개 → 7개 | 6-1 표와 관계선은 추가됐는데 ERD 본문에 컬럼이 없었음 | 2026-12-07 | 김성섭 |
| 8 | 6-3 물리 ERD | KIMCHI_INFERENCEEVENT `ai_model_id` → `model_id` | 6-1 표와 맞춤 (`model_id` 확정) | 2026-12-07 | 김성섭 |
| 9 | 6-3 물리 ERD | KIMCHI_USER `password` 길이 128 → 255 | 6-1 표(255)와 맞춤 | 2026-12-07 | 김성섭 |
| 10 | 공통 기준 > 시간 | "기준 시간대는 한국시간" → "DB에는 UTC로 저장, 화면 표시·집계는 한국시간" | 02·03·05·07과 코드(`USE_TZ = True`) 기준에 맞춤 | 2026-12-07 | 권지현 |
| 11 | 6-1 kimchi_device | `device_status` 설명 "장치 상태" → "장치가 켜져 있는지 (TRUE = 켜짐, FALSE = 꺼짐)" | 12/8 팀 결정 | 2026-12-08 | 권지현 |
| 12 | 6-1 kimchi_aimodel, 6-1 summary 예시 | `model_key` 예시를 `kimchi_yolo_v4_1s`로 (migration 0009), V2 SKIP 예시에 12/10 상태 메모 | 12/10 코드(`feature/drf-setup` f52117d, df0ea9b)와 맞춤 | 2026-12-10 | 권지현 |
| 13 | 공통 기준, 6-1, 6-2, 6-3 | `kimchi_device`·`device_id`와 UNIQUE·CHECK 취소선, ERD는 `%%` 주석, 테이블 7개·FK 6개, FK마다 PROTECT/CASCADE 표시, AIModel v1 INACTIVE | 12/10 코드 (2e0838f, migration 0010·0011) | 2026-12-14 | 권지현 |
| 14 | 6-1 kimchi_martsnapshot summary | `source` `silver`, `missing_silver_days`, V2 PASS·V8 예시, 검증 V1~V9 | 12/10 코드 (55cd50c, Mart가 Silver 읽기) | 2026-12-14 | 권지현 |
| 15 | 6-1 kimchi_inspectionjob, 6-2 CHECK | `status` RUNNING(0012), CHECK 4가지, `durations_ms` 예시에 `queue_wait`·`save` | 12/16 10회차 비동기 (48a6281·4a937e4) | 2026-12-16 | 권지현 |
