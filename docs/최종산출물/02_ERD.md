# 02. ERD

김치 이물 검사 · 4조 · **최종 산출물** · 기준일 2026-12-15 · 기준 코드 `feature/drf-setup` a2eb236

어떤 데이터를 어떤 단위로 저장하는지(데이터 정의) → 개념 ERD → 논리 ERD·Data Mart 순서로 설계한다.

- 이 문서는 아래 원래 문서의 내용을 **옮기기만** 했다 (내용 변경 없음). 원래 문서는 `docs/작업문서/`에 그대로 있고, 버전은 Git 커밋으로 관리한다.
- 원래 문서: `02_데이터정의서.md`, `04_개념ERD.md`, `05_논리ERD_DataMart설계서.md`
- 🟨 <mark>📷 이미지 첨부</mark> (노란 칸) = 캡처를 넣을 자리. 김치 사진(NDA)은 흐리게 가리고, 토큰·쿠키·비밀번호가 보이는 캡처는 넣지 않는다. 이미지는 `docs/images/`에 둔다.

## 목차

1. [수정 내역](#수정-내역)
2. [1부. 데이터 정의](#1부-데이터-정의)
   - [2-1. 저장 단위(Grain)](#2-1-저장-단위grain)
   - [2-2. AI 입력·출력 데이터](#2-2-ai-입력출력-데이터)
   - [2-3. 데이터 항목 정의](#2-3-데이터-항목-정의)
   - [2-4. 판정 기준](#2-4-판정-기준)
   - [2-5. 저장 정책](#2-5-저장-정책)
   - [2-6. 팀에서 정해야 할 것](#2-6-팀에서-정해야-할-것)
3. [2부. 개념 ERD](#2부-개념-erd)
   - [4-1. 엔티티 도출표](#4-1-엔티티-도출표)
   - [4-2. 개념 ERD](#4-2-개념-erd)
   - [4-3. 한 문장 설명](#4-3-한-문장-설명)
4. [3부. 논리 ERD · Data Mart](#3부-논리-erd--data-mart)
   - [5-1. 논리 ERD](#5-1-논리-erd)
   - [5-2. 테이블 관계](#5-2-테이블-관계)
   - [5-3. Lakehouse 구성 (원본·정제 적재 계층)](#5-3-lakehouse-구성-원본정제-적재-계층)
   - [5-4. Data Mart 설계서 (집계·조회 계층)](#5-4-data-mart-설계서-집계조회-계층)
   - [5-5. Mart 컬럼 명세](#5-5-mart-컬럼-명세)
   - [5-6. Lakehouse → Mart 매핑 (Source-to-Target)](#5-6-lakehouse--mart-매핑-source-to-target)

---

## 수정 내역

원래 문서들의 수정 내역을 날짜순으로 합쳤다 (같은 날은 원래 문서 순서).

| 날짜 | 원래 문서 | 번호·버전 | 수정 내용 | 수정 이유 | 작성자 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-04 | 02 데이터정의서 | 1 | [저장 단위 / 데이터 항목 정의] InferenceFeedback 테이블 삭제 (취소선으로 표기) | feedback 삭제 | 권지현 |
| 2026-12-04 | 05 논리ERD·Mart | (초안) | [5-1~5-6] `daily_inspection_summary`·`daily_defect_summary` 2종 기준으로 `Lakehouse → Mart` 순서 정리 | Mart 설계 (todolist TODO_20261204 14~17, 진행완료기록 12/4 Mart 설계) | 김도은 |
| 2026-12-07 | 02 데이터정의서 | 2 | [2-2, 2-4] 출력·판정 예시의 클래스 이름과 번호를 클래스표와 맞춤 (갈변 2 → 병해·갈변 5 등), 클래스표 아래 문장을 "dataset.yaml과 같음"으로 변경 | 예시가 클래스표(dataset.yaml)와 달랐음 | 권지현 |
| 2026-12-07 | 02 데이터정의서 | 3 | [2-2] FastAPI가 신뢰도 0.10 미만을 먼저 버린다는 내용(`CONF_MIN`), 해상도 1920·GPU·더미 모드, 박스 좌표 기준 추가 | 현재 코드(ai_service/main.py)에 있는데 문서에 없었음. 0.10과 threshold를 헷갈리지 않게 함 | 권지현 |
| 2026-12-07 | 02 데이터정의서 | 4 | [2-3 시간 컬럼, 2-5 시간 저장] "한국시간으로 저장" → "UTC로 저장, 한국시간으로 표시·집계" | `USE_TZ = True`라 DB에는 UTC로 저장됨. 팀 기준(UTC 저장, KST 표시)과 맞춤 | 권지현 |
| 2026-12-07 | 02 데이터정의서 | 5 | [2-3 InspectionJob.request_id] 생성 위치를 "브라우저가 보내면 그 값, 없으면 Django가 생성"으로, 409 DUPLICATE_REQUEST 추가 | 현재 코드(views.inspect) 기준 | 권지현 |
| 2026-12-07 | 02 데이터정의서 | 6 | [2-4, 2-5] `fal_btn` 설명과 "신고 조합 UNIQUE" 취소선 처리 | feedback 삭제 때 남아 있던 문장 | 권지현 |
| 2026-12-07 | 02 데이터정의서 | 7 | [2-5 이미지 저장 위치, 2-6 threshold] 허용 확장자와 전부 저장 안 함 규칙 추가, threshold 코드 기본값 0.5와 설정 위치 추가 | 현재 코드(ImageView.post, settings.py) 기준 | 권지현 |
| 2026-12-07 | 02 데이터정의서 | 8 | [2-3 UploadedImage·Device, 2-6] UploadedImage에 `device_id`(필수), Device에 `device_status` 추가, 2-6 Device 연결 항목 완료 처리와 장치 등록 방법 항목 추가 | 05·06에서 Device ↔ UploadedImage 연결 확정 (김성섭) | 권지현 |
| 2026-12-07 | 02 데이터정의서 | 9 | [2-3 InferenceEvent, 2-5 모델 버전 기록] `ai_model_id` → `model_id` | 05·06·07에서 `model_id`로 확정 | 권지현 |
| 2026-12-07 | 04 개념ERD | 1 | [4-2 개념 ERD] Data Mart 이름 `mart_daily` → `daily_inspection_summary`, `mart_defect_type` → `daily_defect_summary` | 03 KPI정의서·05 논리ERD에서 확정한 Mart 이름과 맞춤 (이름 규칙 통일) | 권지현 |
| 2026-12-07 | 04 개념ERD | 2 | [4-1 엔티티 도출표, 4-2, 4-3] InferenceFeedback 행 취소선, 개념 ERD의 오판 신고 노드·연결선과 4-3의 신고 문장 삭제 | feedback 삭제 (2026-12-04 결정, 02·05·06에는 이미 반영됨) | 권지현 |
| 2026-12-07 | 04 개념ERD | 3 | [4-2 개념 ERD, 4-3] Device ↔ UploadedImage 연결선 추가, "Device는 연결하지 않는다" 설명 변경, 4-3 문장에 장치 추가 | 05·06에서 Device ↔ UploadedImage 1:N 연결 확정 (김성섭) | 권지현 |
| 2026-12-07 | 05 논리ERD·Mart | (v1.0) | InferenceFeedback 삭제, MART_SNAPSHOT 추가, Mart 저장 형식(Parquet + JSON, `drf/lake/mart/`)·생성 방식(`build_mart`) 확정, 검증 기준에 Step 7 V1·V3 연결 | feedback 기능 삭제, Lakehouse·Mart 저장 형식 확정 (todolist TODO_20261207_인증 16, 진행완료기록 12/7 Mart 구현) | 김도은 |
| 2026-12-07 | 05 논리ERD·Mart | (1~6 전) | [5-1, 5-2] 5-1 논리 ERD에 Device 테이블 추가, 5-2 테이블 관계 추가 | Device ↔ UploadedImage 연결 (todolist TODO_20261207_인증 27, 12/10 Device 삭제 → 수정 내역 8) | 김성섭 |
| 2026-12-07 | 05 논리ERD·Mart | 1 | [제목] 제목 앞 오타(`ㅗ`) 삭제 | 오타 | 김성섭 |
| 2026-12-07 | 05 논리ERD·Mart | 2 | [5-1 DEVICE] 두 줄로 적힌 `device_code`(int, string)를 `string device_code UK` 한 줄로 정리 | 중복 표기. 실제 자료형은 VARCHAR(50), 중복 불가 | 김성섭 |
| 2026-12-07 | 05 논리ERD·Mart | 3 | [5-1 UPLOADED_IMAGE] `device_id FK` 자료형 string → int | DEVICE의 PK(int)를 가리키는 FK | 김성섭 |
| 2026-12-07 | 05 논리ERD·Mart | 4 | [5-1 INSPECTION_JOB] `requset_id` → `request_id` | 오타 | 김성섭 |
| 2026-12-07 | 05 논리ERD·Mart | 5 | [5-1 INFERENCE_EVENT] 두 줄로 적힌 `model_id FK`를 한 줄로 정리 | 중복 표기 | 김성섭 |
| 2026-12-07 | 05 논리ERD·Mart | 6 | [5-1 설명] "DEVICE는 연결선이 없는 독립 테이블" → "UPLOADED_IMAGE와 1:N으로 연결" | Device ↔ UploadedImage 연결 추가에 맞춤 | 김성섭 |
| 2026-12-08 | 02 데이터정의서 | 10 | [2-3 UploadedImage.device_id, 2-6] `device_id` 생성 위치를 "PC 고정 `device_code`로 Device를 찾아 저장"으로, 2-6에 장치 선택 방법 완료 항목 추가 | 장치는 화면에서 고르지 않고 PC 고정값으로 정함 (12/8 팀 결정) | 권지현 |
| 2026-12-08 | 02 데이터정의서 | 11 | [2-3 Device.device_status, 2-6] `device_status` 의미를 "장치가 켜져 있는지 (True = 켜짐, False = 꺼짐)"로 확정 | 12/8 팀 결정 | 권지현 |
| 2026-12-08 | 02 데이터정의서 | 12 | [2-6 threshold] 제안값 "전 클래스 0.5, 병해·갈변만 0.20" 추가 | 08 API 명세서 v0.5 결정 사항과 맞춤 | 권지현 |
| 2026-12-09 | 02 데이터정의서 | 13 | [2-6 threshold] threshold 확정: 병해·갈변 0.20 / 나머지 0.50, `.env`로 변경, 서비스 모델 `kimchi_yolo_v4_1s` | 12/9 모델 개선 결과 합의 (TODO_20261209 1·3번) | 권지현 |
| 2026-12-09 | 02 데이터정의서 | 14 | [2-3 AIModel, 2-4] model_key 예시를 서비스 모델 `kimchi_yolo_v4_1s`로, 2-4 판정 예시가 0.5 한 값 기준이라는 것과 확정 기준(병해 0.20) 안내 추가 | 문서 일관성 확인 (12/9) | 권지현 |
| 2026-12-10 | 02 데이터정의서 | 15 | [2-2 AI 출력 예시] 예시 `model_key`를 `kimchi_yolo_v1` → `kimchi_yolo_v4_1s` | 서비스 모델과 맞춤. AIModel에 v4_1s 줄은 migration 0009로 들어감 (`feature/drf-setup` f52117d) | 권지현 |
| 2026-12-10 | 05 논리ERD·Mart | 7 | [5-3 Lakehouse 구성] 현재 상태 "Bronze·Silver 보류" → 구현됨(`build_bronze`·`build_silver`), Mart는 아직 운영 DB를 읽는다고 명시. 핵심 엔티티에 `UploadedImage` 추가 | 12/10 `feature/drf-setup` df0ea9b (김성섭) 반영 | 권지현 |
| 2026-12-14 | 02 데이터정의서 | 16 | [2-1, 2-3 UploadedImage·Device, 2-5 삭제 정책, 2-6] Device 표·`device_id` 취소선, 삭제 규칙 PROTECT·CASCADE, AIModel ACTIVE 하나·v1 INACTIVE, InspectionJob PENDING 정리, 비밀번호 최대 255자 | 12/10 코드 (2e0838f Device 삭제·PROTECT·v1 INACTIVE, b0353af PENDING, 5c2267b 255) | 권지현 |
| 2026-12-14 | 02 데이터정의서 | 17 | [2-2] AI 서버 가중치 경로 `KIMCHI_MODEL_PATH` 필수, 응답 `mode` | 12/14 코드 (21eaf4d F-1·F-2) | 권지현 |
| 2026-12-14 | 04 개념ERD | 4 | [4-1, 4-2 개념 ERD, 4-3] Device 행 취소선, 개념 ERD의 Device 노드를 주석(`%%`)으로, 4-3 문장에서 장치 삭제 | 12/10 Device 삭제 (2e0838f, migration 0010) | 권지현 |
| 2026-12-14 | 05 논리ERD·Mart | 8 | [5-1 논리 ERD, 5-2] DEVICE 엔티티·`device_id`·관계선을 `%%` 주석·취소선으로, 삭제 규칙(PROTECT·CASCADE) 설명 추가 | 12/10 Device 삭제·PROTECT (2e0838f, migration 0010) | 권지현 |
| 2026-12-14 | 05 논리ERD·Mart | 9 | [5-3, 5-4, 5-6] Mart가 Silver를 읽음, 실행 순서, V2 활성·V8·V9 검증, `missing_silver_days`, `build_mart` 최대 366일, Silver 파일 이름·`date_kst` | 12/10 코드 (55cd50c, 김성섭) + 12/14 (e6e5cea 366일, 7cdf03f·93d431b·2267a87 성능) | 권지현 |
| 2026-12-15 | 02 데이터정의서 | 18 | [2-2] FastAPI가 같은 클래스 포함 박스(80% 이상)를 정리해 보낸다는 내용(`CONTAIN_RATIO`) 추가 | 12/15 중복 박스 정리(B안) | 이동윤 |
| 2026-12-15 | 02 데이터정의서 | 19 | [서두, 2-1 UploadedImage, 2-6] 사진 선택 업로드·`folder_name` `upload`, 같은 파일명 다시 올리지 않음(화면·서버, DB UNIQUE 아님), U-7 기준 미달 따로 표시 확정 | 12/15 최종 점검 발견 사항 수정 (84ace67·a2eb236) | 권지현 |
| 2026-12-16 | 02 데이터정의서 | 20 | [2-3 InspectionJob] `status` RUNNING 추가, `durations_ms`에 `queue_wait`·`save`, 10분 넘은 요청 정리 | 10회차 비동기 (migration 0012, 4a937e4) | 권지현 |

---

## 1부. 데이터 정의

원래 문서: `docs/작업문서/02_데이터정의서.md`

무엇을 어떤 단위로 저장할지 정한다. 표 한 줄이 무엇을 뜻하는지(Grain)부터 정해야 통계가 틀어지지 않는다.
기준 문서: `01_요구사항정의서_화면설계서.md`. 각 항목 옆의 REQ ID로 어느 기능 때문에 필요한 데이터인지 추적한다.
Step 1에서 정한 것 중 이 문서에 반영한 결정:
- 클래스 크기 정보는 **B안**: 추론 결과에 모든 검출의 크기 정보를 한 번에 담아 보낸다.
- **UNKNOWN**: 신뢰도가 기준값보다 낮은 검출만 있을 때.
- 이미지는 **작업자 PC의 사진을 브라우저에서 선택해 서버로 올리는 방식**으로 저장한다 (12/15: 폴더 선택 → 사진 선택).
- 사용자 페이지 URL은 kimchi 앱 `urls.py`의 `inspector/`.

### 2-1. 저장 단위(Grain)

| 테이블               | 한 줄의 의미                | 예시 (사진 1장, 이물 3개) | 관련 요구사항                             |
| ----------------- | ---------------------- | ----------------- | ----------------------------------- |
| User              | 사용자 1명                 | 1줄 (가입할 때)        | REQ-AUTH-01~04                      |
| UploadedImage     | 서버에 올린 이미지 1장          | 1줄                | REQ-IMG-01, 02                      |
| AIModel           | AI 모델 1개(버전 포함)        | 1줄 (미리 등록)        | REQ-DASH-05                         |
| ~~Device~~        | ~~검사 장치 1대~~ (12/10 삭제) | —                 | ~~REQ-DASH-05~~                     |
| InspectionJob     | 검사 요청 1회 (`ai_btn` 1번) | 1줄                | REQ-INS-01, 02                      |
| InferenceEvent    | 최종 검사 결과 1건            | 1줄                | REQ-INS-03, 04, REQ-DASH-02, 03     |
| DetectionResult   | 검출된 이물 1개              | 3줄                | REQ-INS-03, REQ-CLS-01, REQ-DASH-04 |
| ~~InferenceFeedback~~ | ~~추론 실패(오판) 신고 1건~~        | ~~0줄 (신고하면 1줄)~~      | ~~REQ-INS-05~~                          |

- **검사 요청 수 ≠ 검사 결과 수**: FastAPI 연결이 실패하면 InspectionJob은 FAILED로 남고 InferenceEvent는 만들어지지 않는다.
- **검사 결과 수 ≠ 검출 이물 수**: 사진 1장에 이물이 3개면 결과는 1건(NG), 검출은 3건이다. 통계에서 섞지 않는다.

### 2-2. AI 입력·출력 데이터

**입력** (ai_gateway → FastAPI)

| 항목 | 형식 | 설명 |
| --- | --- | --- |
| `file` | multipart 이미지 | UploadedImage에 저장된 이미지 파일 |

**출력** (FastAPI → ai_gateway) 예시

```json
{
  "status": "ok",
  "model_key": "kimchi_yolo_v4_1s",
  "mode": "yolo",
  "image_size": {"width": 1920, "height": 1080},
  "detections": [
    {"class_id": 0, "label": "나뭇잎·종이류",      "confidence": 0.92, "box": [120, 340, 180, 410]},
    {"class_id": 1, "label": "플라스틱·돌·금속류", "confidence": 0.81, "box": [560, 220, 640, 300]},
    {"class_id": 5, "label": "병해·갈변",          "confidence": 0.34, "box": [900, 500, 960, 540]}
  ],
  "inference_ms": 14.0
}
```

| 출력 항목 | DB 저장 | 저장 위치 | 이유 |
| --- | --- | --- | --- |
| `model_key` | 저장 | InferenceEvent → AIModel (FK) | 모델별 통계, 재학습 후 비교 |
| `image_size` | 저장 안 함 | — | 화면에서 박스를 그릴 때 응답 값으로만 사용 |
| `detections[].class_id`, `label` | 저장 | DetectionResult | 클래스 목록, 불량 유형별 통계 |
| `detections[].confidence` | 저장 | DetectionResult | 판정(NG·UNKNOWN) 기준 |
| `detections[].box` | 저장 | DetectionResult | 결과 이미지 박스, 크기 정보(B안) |
| `inference_ms` | 저장 | InspectionJob `durations_ms` | 평균 추론 시간 |
| `status` | 저장 안 함 | — | Job 상태(SUCCESS·FAILED)로 대신 기록 |

- 판정(OK·NG·UNKNOWN)은 FastAPI가 아니라 **Django가 판정 규칙(2-4)으로 계산**해서 저장한다. AI 예측값과 서비스 판정값을 분리하기 위해서다.
- 기준 미만 검출도 **모두 저장**한다. UNKNOWN 판정의 근거가 되고, 재학습 데이터로도 쓰인다.
- 단, FastAPI가 **신뢰도 0.10 미만 검출은 먼저 버리고** 보낸다 (`CONF_MIN`). 그래서 DB에는 0.10 이상 검출만 저장된다. 0.10은 잡음을 거르는 값이고, 판정 기준(threshold, 2-4)과는 다른 값이다. 또 **같은 클래스 박스가 다른 박스 안에 80% 이상 들어가면 신뢰도 높은 박스만 보낸다** (`CONTAIN_RATIO`, 12/15) — 같은 자리 중복 검출이 DB·검출 수에 두 번 세지지 않게 하기 위함.
- AI 서버 추론 조건: 입력 해상도 1920 (학습·평가와 같음), GPU가 있으면 GPU 사용. 가중치 경로는 환경변수 `KIMCHI_MODEL_PATH`로만 받고, 없으면 더미 모드로 위 예시와 같은 고정 결과를 돌려준다 (12/14). 응답의 `mode`(`yolo`/`dummy`)로 실제 추론인지 구분한다 (12/14, DB에는 저장 안 함).
- 박스 좌표는 원본 이미지 px 기준 `[x1, y1, x2, y2]`다.

### 2-3. 데이터 항목 정의

#### User — 사용자 (Django 기본 User + is_director)

| 논리명 | 영문명 | 자료형 | 허용값·단위 | 생성 위치 | 필수 | 요구사항 |
| --- | --- | --- | --- | --- | --- | --- |
| 사용자 ID | id | Integer | 자동 증가 | DB | 필수 | 전체 |
| 아이디 | username | String | 중복 불가 | 회원가입 화면 | 필수 | REQ-AUTH-01, 02 |
| 비밀번호 | password | String | 암호화(해시) 값만 저장, 최대 255자 (입력 검수도 255자, 12/10). 확인용 비밀번호는 저장 안 함 | Django | 필수 | REQ-AUTH-01, 02 |
| 관리자 여부 | is_director | Boolean | True = 관리자, False = 작업자 (기본값 False) | 회원가입 | 필수 | REQ-AUTH-04 |
| 가입일 | date_joined | DateTime | UTC로 저장, 화면에는 한국시간(Asia/Seoul)으로 표시 | Django | 필수 | REQ-AUTH-01 |

#### UploadedImage — 업로드 이미지

| 논리명 | 영문명 | 자료형 | 허용값·단위 | 생성 위치 | 필수 | 요구사항 |
| --- | --- | --- | --- | --- | --- | --- |
| 이미지 ID | id | Integer | 자동 증가 | DB | 필수 | REQ-IMG-01 |
| 올린 사용자 | user_id | FK → User | | 로그인 정보 | 필수 | REQ-IMG-01 |
| ~~촬영 장치~~ | ~~device_id~~ | ~~FK → Device~~ | 12/10 Device 삭제로 컬럼 삭제 (migration 0010). 이미지는 PC에서 받는 것으로 설계 | — | — | — |
| 폴더 이름 | folder_name | String | 작업자가 선택한 폴더 이름. 12/15부터 화면은 사진 선택이라 폴더 이름을 알 수 없어 `upload`로 저장 (예전 기록은 폴더 이름 그대로) | 브라우저 | 필수 | REQ-IMG-01 |
| 원본 파일명 | original_name | String | 예: kimchi_001.jpg. 같은 사용자가 같은 파일명을 다시 올리면 저장하지 않음 (12/15, 화면·서버에서 확인 — DB UNIQUE 아님) | 브라우저 | 필수 | REQ-IMG-02 |
| 저장 경로 | file_path | String | media 기준 상대 경로 | Django | 필수 | REQ-IMG-01, 02 |
| 업로드 시간 | uploaded_at | DateTime | UTC로 저장, 화면에는 한국시간(Asia/Seoul)으로 표시 | Django | 필수 | REQ-IMG-01 |

#### AIModel — AI 모델

| 논리명   | 영문명       | 자료형     | 허용값·단위                   | 생성 위치  | 필수  | 요구사항        |
| ----- | --------- | ------- | ------------------------ | ------ | --- | ----------- |
| 모델 ID | id        | Integer | 자동 증가                    | DB     | 필수  | REQ-DASH-05 |
| 모델 키  | model_key | String  | 중복 불가. 예: kimchi_yolo_v4_1s (12/9 서비스 모델) | 관리자 등록 | 필수  | REQ-DASH-05 |
| 버전    | version   | String  | 예: v1.0                  | 관리자 등록 | 필수  | REQ-DASH-05 |
| 상태    | status    | String  | ACTIVE, INACTIVE. ACTIVE는 서비스 모델 하나만, 예전 모델은 지우지 않고 INACTIVE (12/10, v1 → INACTIVE) | 관리자 등록 | 필수  | REQ-DASH-05 |

#### ~~Device — 검사 장치~~ (12/10 삭제)

12/10 결정으로 Device 표를 삭제했다 (migration 0010, 코드는 `[12/10 Device 삭제]` 주석으로 남김). 이미지는 작업자 PC에서 받는 것으로 설계했고, 장치를 다시 쓰게 되면 이 표를 되살린다.

| 논리명 | 영문명 | 자료형 | 허용값·단위 | 생성 위치 | 필수 | 요구사항 |
| --- | --- | --- | --- | --- | --- | --- |
| ~~장치 ID~~ | ~~id~~ | ~~Integer~~ | ~~자동 증가~~ | ~~DB~~ | — | — |
| ~~장치 코드~~ | ~~device_code~~ | ~~String~~ | ~~중복 불가. 예: PC-01, CAM-01~~ | ~~관리자 등록~~ | — | — |
| ~~장치 종류~~ | ~~device_type~~ | ~~String~~ | ~~PC, CAMERA~~ | ~~관리자 등록~~ | — | — |
| ~~장치 상태~~ | ~~device_status~~ | ~~Boolean~~ | ~~장치가 켜져 있는지~~ | ~~관리자 등록~~ | — | — |

#### InspectionJob — 검사 요청

| 논리명 | 영문명 | 자료형 | 허용값·단위 | 생성 위치 | 필수 | 요구사항 |
| --- | --- | --- | --- | --- | --- | --- |
| 검사 요청 ID | id | UUID | 자동 생성 | Django | 필수 | REQ-INS-01 |
| 요청 키 | request_id | String | 중복 불가. 같은 요청 재전송 시 같은 값. 같은 값이 또 오면 409 DUPLICATE_REQUEST | 브라우저(JS)가 보내면 그 값, 안 보내면 Django가 생성 | 필수 | REQ-INS-02 |
| 요청 사용자 | user_id | FK → User | | 로그인 정보 | 필수 | REQ-INS-01 |
| 검사 이미지 | image_id | FK → UploadedImage | | 선택된 이미지 | 필수 | REQ-INS-01 |
| 처리 상태 | status | String | PENDING(대기열), RUNNING(worker 처리 중, 12/16), SUCCESS, FAILED. 오류로 끝나면 FAILED, 서버를 켤 때 10분 넘은 PENDING·RUNNING도 FAILED로 정리 (12/10, 12/16 개정) | Django·worker | 필수 | REQ-INS-01 |
| 처리 시간 | durations_ms | JSON | ms. 12/16부터 `queue_wait`(큐 대기)·`ai_http`·`inference`·`save`(저장)·`total`. 예: {"queue_wait": 75.9, "ai_http": 264.8, "inference": 149.2, "save": 10.1, "total": 297.9} | worker + FastAPI | 선택 | REQ-DASH-02 |
| 요청 시간 | created_at | DateTime | UTC로 저장, 화면에는 한국시간(Asia/Seoul)으로 표시 | Django | 필수 | REQ-INS-01 |

#### InferenceEvent — 검사 결과

| 논리명 | 영문명 | 자료형 | 허용값·단위 | 생성 위치 | 필수 | 요구사항 |
| --- | --- | --- | --- | --- | --- | --- |
| 결과 ID | id | Integer | 자동 증가 | DB | 필수 | REQ-INS-04 |
| 결과 키 | event_id | String | 중복 불가 | Django | 필수 | REQ-INS-02 |
| 검사 요청 | job_id | FK → InspectionJob | 요청 1건당 결과 최대 1건 (UNIQUE) | Django | 필수 | REQ-INS-01 |
| 사용 모델 | model_id | FK → AIModel | FastAPI의 model_key로 찾음 | Django | 필수 | REQ-DASH-05 |
| 최종 판정 | decision | String | OK, NG, UNKNOWN | Django 판정 규칙 (2-4) | 필수 | REQ-INS-04, REQ-DASH-02, 03 |
| 판정 기준값 | threshold | Float | 0~1. 판정할 때 쓴 신뢰도 기준 | Django 설정값 | 필수 | REQ-INS-04 |
| 기록 시간 | recorded_at | DateTime | UTC로 저장, 화면에는 한국시간(Asia/Seoul)으로 표시 | Django | 필수 | REQ-DASH-02, 03 |

#### DetectionResult — 검출 이물

| 논리명 | 영문명 | 자료형 | 허용값·단위 | 생성 위치 | 필수 | 요구사항 |
| --- | --- | --- | --- | --- | --- | --- |
| 검출 ID | id | Integer | 자동 증가 | DB | 필수 | REQ-CLS-01 |
| 검사 결과 | inference_event_id | FK → InferenceEvent | | Django | 필수 | REQ-INS-03 |
| 클래스 번호 | class_id | Integer | 0~6 (2-4 클래스표) | FastAPI | 필수 | REQ-CLS-01, REQ-DASH-04 |
| 클래스 이름 | label | String | 2-4 클래스표의 이름 | FastAPI | 필수 | REQ-INS-03, REQ-CLS-01 |
| 신뢰도 | confidence | Float | 0~1 | FastAPI | 필수 | REQ-INS-04 |
| 박스 좌표 | box | JSON | px, [x1, y1, x2, y2] | FastAPI | 필수 | REQ-INS-03 |
| 기준 통과 여부 | is_valid | Boolean | confidence ≥ threshold면 True | Django | 필수 | REQ-INS-04, REQ-CLS-01 |

크기 정보(B안)는 박스 좌표로 계산해서 응답에 함께 담는다. 저장하지 않고 계산해서 보여준다.

- 가로 = x2 − x1 (px)
- 세로 = y2 − y1 (px)
- 면적 = 가로 × 세로 (px²)

#### ~~InferenceFeedback — 추론 실패 신고~~ (2026-12-04, 삭제)

| ~~논리명~~    | ~~영문명~~                | ~~자료형~~                 | ~~허용값·단위~~                   | ~~생성 위치~~        | ~~필수~~  | ~~요구사항~~       |
| ------ | ------------------ | ------------------- | ------------------------ | ------------ | --- | ---------- |
| ~~신고 ID~~  | ~~id~~                 | ~~Integer~~             | ~~자동 증가~~                    | ~~DB~~           | ~~필수~~  | ~~REQ-INS-05~~ |
| ~~검사 결과~~  | ~~inference_event_id~~ | ~~FK → InferenceEvent~~ |                          | ~~`fal_btn` 클릭~~ | ~~필수~~  | ~~REQ-INS-05~~ |
| ~~신고 사용자~~ | ~~user_id~~            | ~~FK → User~~           | ~~같은 사용자가 같은 결과를 두 번 신고 불가~~ | ~~로그인 정보~~       | ~~필수~~  | ~~REQ-INS-05~~ |
| ~~신고 시간~~  | ~~created_at~~         | ~~DateTime~~            | ~~한국시간 (Asia/Seoul)~~        | ~~Django~~       | ~~필수~~  | ~~REQ-INS-05~~ |

### 2-4. 판정 기준

#### 판정값

`threshold`(신뢰도 기준값)는 12/9 확정: **병해·갈변(class 5) 0.20 / 나머지 0.50** (2-6). 아래 예시는 설명을 쉽게 하려고 **모든 클래스 0.5 한 값**으로 계산했다. 확정 기준으로는 병해·갈변 0.34도 기준 통과(NG 쪽)다.

| 값 | 의미 | 김치 프로젝트 기준 | 저장 위치 |
| --- | --- | --- | --- |
| OK | 검사 기준에 맞음 | 검출이 0개 | InferenceEvent.decision |
| NG | 검사 기준에 맞지 않음 | 신뢰도 ≥ threshold인 검출이 1개 이상 | InferenceEvent.decision |
| UNKNOWN | 정상·불량을 정할 수 없음 | 검출은 있지만 모두 신뢰도 < threshold | InferenceEvent.decision |
| FAILED | 검사 작업 자체가 실패 (처리 상태) | FastAPI 연결 실패, 시간 초과, 응답 형식 오류 | InspectionJob.status (판정값 아님) |

판정 예시 (threshold 0.5):

| 검출 결과 | 판정 |
| --- | --- |
| 없음 | OK |
| 나뭇잎·종이류 0.92, 플라스틱·돌·금속류 0.81, 병해·갈변 0.34 | NG |
| 병해·갈변 0.34 | UNKNOWN |
| FastAPI 응답 없음 | Job = FAILED, 결과 없음 |

- **NG와 FAILED는 다르다.** NG는 검사 결과이고, FAILED는 검사를 하지 못한 것이다.
- ~~**추론 실패 버튼(`fal_btn`)과 FAILED도 다르다.** `fal_btn`은 사람이 "AI 결과가 틀렸다"고 판단한 기록(InferenceFeedback)이고, FAILED는 추론 자체가 안 된 것이다.~~ (2026-12-04 feedback 삭제)

#### 클래스표 (0~6)

학습한 YOLO 모델의 클래스 순서와 반드시 같게 맞춘다.

| class_id | label      | 설명  |
| -------- | ---------- | --- |
| 0        | 나뭇잎·종이류    |     |
| 1        | 플라스틱·돌·금속류 |     |
| 2        | 나뭇가지류      |     |
| 3        | 벌레류        |     |
| 4        | 고무장갑       |     |
| 5        | 병해·갈변      |     |
| 6        | 파·고추       |     |

위 번호와 이름은 모델 `configs/dataset.yaml`의 names와 같다 (2026-12-07 확인). FastAPI는 이 이름을 `label`로 그대로 보낸다.

### 2-5. 저장 정책

| 항목 | 우리 팀 기준 |
| --- | --- |
| 컬럼명 규칙 | 영문 snake_case. FK는 `대상_id` (예: `user_id`, `inference_event_id`) |
| 시간 저장 | DB에는 **UTC로 저장**한다 (`USE_TZ = True`). `TIME_ZONE = "Asia/Seoul"`이라 화면 표시와 일별 통계 날짜는 **한국시간**으로 바꿔서 쓴다. 예: 12/07 08:30(KST) = DB 12/06 23:30(UTC) → 12/07 통계에 들어감 |
| 측정하지 않은 값 | NULL로 저장 (0이나 빈 문자열로 채우지 않음) |
| 중복 방지 | `request_id`(검사 요청)와 `event_id`(결과) UNIQUE. ~~신고는 (결과, 사용자) 조합 UNIQUE~~ (feedback 삭제) |
| 이미지 저장 위치 | 작업자 PC 폴더의 이미지를 서버 `media/inspector/YYYY/MM/DD/`에 저장하고, DB에는 경로만 기록. 허용 확장자 jpg · jpeg · png · bmp. 하나라도 이미지가 아니면 전부 저장하지 않음 |
| 결과 이미지 | 박스를 그린 이미지는 따로 저장하지 않음. 원본 이미지 + 박스 좌표로 화면에서 그림 |
| 모델 버전 기록 | 결과마다 실제 추론에 쓴 모델을 `model_id`로 기록. 재학습하면 새 `model_key`로 등록 |
| 판정 규칙 기록 | 결과마다 판정에 쓴 `threshold` 저장. 기준값이 바뀌어도 과거 판정 근거를 추적 가능 |
| 개인정보·보관 기간 | 아이디와 암호화된 비밀번호만 저장. 보관 기간은 (팀 확정 필요) |
| 삭제 정책 | 검사 기록은 삭제하지 않음 (통계 정합성). 12/10부터 DB가 막는다: 사용자·이미지·AI 모델은 **PROTECT**(검사 기록이 있으면 삭제 불가), 검사 요청 → 결과 → 검출 이물은 **CASCADE**(한 세트로 같이 삭제). 삭제 권한은 관리자만 (팀 확정 필요) |

### 2-6. 팀에서 정해야 할 것

- [x] **threshold 값**: NG와 UNKNOWN을 가르는 신뢰도 기준. ✅ **병해·갈변(class 5) 0.20 / 나머지 0.50**, 기준값은 `.env`로 바꿀 수 있게 (12/9 합의). 서비스 모델 `kimchi_yolo_v4_1s`의 v4.1 평가셋 결과(병해 F1 .594) 기준. 실험이 계속 중이라 값은 바뀔 수 있음 (08 0절). 아래 2-4 예시는 0.5 한 값 기준으로 둠
- [x] **클래스표 0~6**: 모델 `data.yaml`과 같은 번호·이름으로 채우기
- [x] **클래스 목록(U-7)에 셀 검출**: 기준 이상만 셀지, 기준 미만도 따로 보여줄지 => 초안은 기준 이상만 카운트. 12/15 확정: 클래스별 개수는 기준 이상만, 기준 미만은 회색 "기준 미달 n개" 줄로 따로 보여주고 종합(U-11)에 `below_threshold` 개수를 더함 (DB 저장값은 그대로, 응답에서 계산)
- [x] ~~**Device 연결 방식**: UploadedImage에 `device_id` FK (NULL 불가)로 연결 (2026-12-07)~~ → **12/10 Device 삭제**
- [x] ~~**장치 선택 방법**: PC에 고정된 `device_code`로 정함 (12/8)~~ → 12/10 Device 삭제로 해당 없음
- [x] ~~**`device_status` 의미**: 장치가 켜져 있는지 (12/8)~~ → 12/10 Device 삭제로 해당 없음
- [x] ~~**장치 등록 방법, `device_status` 기본값**~~ → 12/10 Device 삭제로 해당 없음
- [x] **삭제 규칙(on_delete)**: 사용자·이미지·AI 모델 PROTECT, 요청 → 결과 → 검출 CASCADE (12/10)
- [x] **예전 모델 상태**: `kimchi_yolo_v1`은 지우지 않고 INACTIVE (12/10)
- [ ] **개인정보 보관 기간, 삭제 권한** => 초안은 없는 것으로. ==논의필요==

---

## 2부. 개념 ERD

원래 문서: `docs/작업문서/04_개념ERD.md`

컬럼과 자료형은 아직 정하지 않고, 따로 관리할 대상(엔티티)과 그 연결만 정한다.
기준 문서: `01_요구사항정의서_화면설계서.md`, `02_데이터정의서.md`

### 4-1. 엔티티 도출표

| 요구사항 (Step 1 ID) | 도출된 엔티티 | 한 줄 의미 (Step 2) |
| --- | --- | --- |
| REQ-AUTH-01~04 회원가입하고 로그인한다. 관리자만 관리자 페이지에 들어간다 | User | 사용자 1명 |
| REQ-IMG-01, 02 작업자 PC 폴더의 이미지를 올리고 목록에서 고른다 | UploadedImage | 서버에 올린 이미지 1장 |
| REQ-INS-01, 02 작업자가 추론 버튼으로 검사를 요청한다 | InspectionJob | 검사 요청 1회 |
| REQ-INS-03, 04 AI가 추론하고 OK·NG·UNKNOWN으로 판정한다 | InferenceEvent | 검사 결과 1건 |
| REQ-INS-03, REQ-CLS-01 결과 이미지에 이물 박스를 그리고 클래스별 개수를 보여준다 | DetectionResult | 검출된 이물 1개 |
| ~~REQ-INS-05 작업자가 AI 결과가 틀렸다고 신고한다~~ | ~~InferenceFeedback~~ | ~~오판 신고 1건~~ (2026-12-04 삭제) |
| REQ-DASH-05 관리자가 AI 모델 현황을 본다 | AIModel | AI 모델 1개 |
| ~~REQ-DASH-05 관리자가 장치 현황을 본다~~ | ~~Device~~ | ~~검사 장치 1대~~ (2026-12-10 삭제) |
| REQ-DASH-02~04 관리자가 오늘·날짜별·불량 유형별 통계를 본다 | Data Mart | 집계 결과 (운영 테이블 아님) |

### 4-2. 개념 ERD

텍스트를 고치면 연결을 바꿀 수 있다. 실선은 업무 관계, 점선은 통계 집계 흐름이다.

```mermaid
flowchart TD
    U["User · 사용자"] --- I["UploadedImage · 업로드 이미지"]
    U --- J["InspectionJob · 검사 요청"]
    I --- J
    J --- E["InferenceEvent · 검사 결과"]
    A["AIModel · AI 모델"] --- E
    E --- D["DetectionResult · 검출 이물"]
    %% [12/10 Device 삭제] V["Device · 검사 장치"] --- I
    E -. 날짜별 집계 .-> M1["Data Mart · daily_inspection_summary"]
    D -. 불량 유형별 집계 .-> M2["Data Mart · daily_defect_summary"]
```

- ~~Device는 UploadedImage와 연결한다~~ → 12/10 Device를 삭제했다. 이미지는 작업자 PC에서 받는 것으로 설계해 장치를 따로 기록하지 않는다. 운영 현황(A-7)은 AI 모델과 AI 서버 연결 상태만 보여준다.

### 4-3. 한 문장 설명

작업자가 PC 폴더의 이미지를 올리고 검사를 요청하면, AI 모델이 추론해서 검사 결과와 검출 이물을 저장하고, 관리자는 결과를 날짜별·불량 유형별로 집계해서 본다.

---

## 3부. 논리 ERD · Data Mart

원래 문서: `docs/작업문서/05_논리ERD_DataMart설계서.md`

테이블별 컬럼, PK·FK, 관계(1:N 등)를 정하고, 통계용 Data Mart도 함께 설계한다. 기준 문서: `02_데이터정의서.md`(컬럼), `03_KPI정의서.md`(Mart), `04_개념ERD.md`(엔티티) 자료형은 이 단계에서는 일반 이름(string, int, float, bool, datetime, json, uuid)으로 적고, 실제 PostgreSQL 자료형은 Step 6에서 정한다.

### 5-1. 논리 ERD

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

### 5-2. 테이블 관계

| 관계                               | 유형     | 이유                                                          |
| -------------------------------- | ------ | ----------------------------------------------------------- |
| User → UploadedImage             | 1:N    | 한 사용자가 이미지를 여러 장 올린다                                        |
| User → InspectionJob             | 1:N    | 한 사용자가 검사를 여러 번 요청한다                                        |
| UploadedImage → InspectionJob    | 1:N    | 같은 이미지를 여러 번 검사할 수 있다 (재검사)                                 |
| InspectionJob → InferenceEvent   | 1:0..1 | 요청이 성공하면 결과 1건, FAILED면 결과 없음. `job_id` UNIQUE로 1건 넘지 않게 막음 |
| AIModel → InferenceEvent         | 1:N    | 한 모델로 여러 번 추론한다                                             |
| InferenceEvent → DetectionResult | 1:N    | 검사 결과 1건에 이물이 0~N개 검출된다                                     |
| ~~Device → UploadedImage~~       | ~~1:N~~ | 12/10 Device 삭제                                              |

### 5-3. Lakehouse 구성 (원본·정제 적재 계층)

운영 DB에서 발생한 검사·추론·검출 이력을 보관하고 Data Mart 집계에 공급하는 기반 계층이다.

| **항목** | **정의**                                                                                           |
| ------ | ------------------------------------------------------------------------------------------------ |
| 계층 역할  | 검사 요청, 추론 결과, 검출 상세 데이터를 표준 스키마로 적재·보관하여 Mart 집계의 원천 제공                                          |
| 핵심 엔티티 | `UploadedImage`, `InspectionJob`, `InferenceEvent`, `DetectionResult` (Bronze 파일 4개)                                             |
| 기준 시간대 | 저장은 UTC(`TIMESTAMPTZ`), Mart 집계 시 한국시간(`KST`, `Asia/Seoul`)으로 변환                                 |
| 저장 형식  | Parquet + JSON (교과 13 방식), 위치 `drf/lake/` (GitHub에 올리지 않음)                                       |
| 현재 상태  | ✅ **Bronze·Silver 구현** (12/10, 김성섭, `feature/drf-setup` df0ea9b). Bronze = 운영 DB 하루치를 그대로 JSONL로(`build_bronze`, 파일 4개), Silver = Bronze를 정리해 Parquet로(`build_silver`, 파일 2개, 검증 S1~S5). ✅ **12/10부터 Mart는 Silver를 읽는다** (55cd50c). 실행 순서 `build_bronze` → `build_silver` → `build_mart`. 12/14 큰 데이터에서도 메모리를 덜 쓰게 Bronze 쓰기·Silver 검증을 고쳤다 (결과 같음) |
| 후속 연결  | Lakehouse 데이터를 일자(KST)·클래스 단위로 집계하여 5-4 Data Mart(2종)에 적재                                        |

### 5-4. Data Mart 설계서 (집계·조회 계층)

공통 생성 방식

- 화면: 관리자 통계 API(`dashboard_stats`)가 요청할 때마다 **운영 DB**에서 집계한다 (저장 안 함).
- 파일: `python manage.py build_mart [--start --end]`(기본 최근 7일, 최대 366일 — 12/14)로 **Silver Parquet**를 읽어 집계해 `drf/lake/mart/<YYYYMMDD_HHMMSS>/`에 저장하고, 실행 기록을 `MartSnapshot`에 남긴다 (12/10 운영 DB → Silver). Silver가 없는 날짜는 0으로 채우고 `summary.missing_silver_days`에 남긴다.
- 두 경로의 숫자가 같은지는 검증 **V8**(날짜별 판정 수·클래스별 검출 수)·**V9**(평균 추론 시간)가 확인한다 → 화면 숫자 = Mart 파일 숫자 (12/10, Step 7 7-2).

#### 1) `daily_inspection_summary` — 날짜별 제품 검사 현황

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

#### 2) `daily_defect_summary` — 날짜 + 불량 유형별 검출 현황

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

### 5-5. Mart 컬럼 명세

#### `daily_inspection_summary`

|**컬럼명**|**역할**|**자료형**|
|---|---|---|
|date|집계 날짜 (KST)|date|
|ok_count|정상 수 (KPI-02)|int|
|ng_count|불량 수 (KPI-03)|int|
|unknown_count|판정불가 수 (KPI-04)|int|
|total_count|전체 검사 수 (KPI-01)|int|
|avg_inference_ms|평균 추론 시간 (KPI-06)|float, 결과 없으면 NULL|

- 불량 판정률(KPI-05)은 저장하지 않고 화면에서 `ng_count ÷ (ok_count + ng_count)`로 계산한다.

#### `daily_defect_summary`

|**컬럼명**|**역할**|**자료형**|
|---|---|---|
|date|집계 날짜 (KST)|date|
|class_id|클래스 번호 0~6|int|
|label|클래스 이름|string|
|detect_count|기준 통과 검출 수 (KPI-07)|int|

### 5-6. Lakehouse → Mart 매핑 (Source-to-Target)

12/10부터 Mart 원본은 Silver 파일 2개다: 결과 = `silver_inspection_events.parquet`, 검출 = `silver_detections.parquet` (`lake/silver/<날짜>/`). 날짜는 Silver가 미리 만든 `date_kst`를 쓴다. 아래 표의 원본 이름은 Silver가 가져온 운영 DB 컬럼 기준이다.

#### `daily_inspection_summary`

|**Lakehouse 원본**|**변환 규칙**|**Mart 컬럼**|
|---|---|---|
|`InferenceEvent.recorded_at`|한국시간 기준 날짜만 추출|`date`|
|`InferenceEvent.decision`|`OK` 개수|`ok_count`|
|`InferenceEvent.decision`|`NG` 개수|`ng_count`|
|`InferenceEvent.decision`|`UNKNOWN` 개수|`unknown_count`|
|`InferenceEvent.id`|전체 개수|`total_count`|
|`InspectionJob.durations_ms.inference`|결과가 있는 Job(`job_id`로 연결)의 평균|`avg_inference_ms`|

#### `daily_defect_summary`

|**Lakehouse 원본**|**변환 규칙**|**Mart 컬럼**|
|---|---|---|
|`InferenceEvent.recorded_at`|`DetectionResult` → `InferenceEvent`로 연결해 KST 날짜 추출|`date`|
|`DetectionResult.class_id`|원본 값 유지|`class_id`|
|`DetectionResult.label`|원본 값 유지|`label`|
|`DetectionResult.id`|`is_valid = True`만 골라서 개수|`detect_count`|
