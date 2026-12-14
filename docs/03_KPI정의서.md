# Step 3. KPI 정의서

관리자가 볼 통계와 계산식을 코드를 쓰기 전에 정한다. 여기서 필요한 원본 데이터가 Step 2에 없으면 Step 2를 고친다.
기준 문서: `01_요구사항정의서_화면설계서.md`(REQ-DASH-02~05), `02_데이터정의서.md`

## 3-1. KPI 목록

| KPI ID | KPI | 계산식 | 필요한 원본 데이터 | 집계 단위 | 표시 화면 | 요구사항 |
| --- | --- | --- | --- | --- | --- | --- |
| KPI-01 | 전체 검사 수 | InferenceEvent 건수 | InferenceEvent.id, recorded_at | 오늘 / 날짜별 | A-4, A-5 | REQ-DASH-02, 03 |
| KPI-02 | 정상 수 | decision = OK 건수 | InferenceEvent.decision | 오늘 / 날짜별 | A-4, A-5 | REQ-DASH-02, 03 |
| KPI-03 | 불량 수 | decision = NG 건수 | InferenceEvent.decision | 오늘 / 날짜별 | A-4, A-5 | REQ-DASH-02, 03 |
| KPI-04 | 판정불가 수 | decision = UNKNOWN 건수 | InferenceEvent.decision | 오늘 / 날짜별 | A-4, A-5 | REQ-DASH-02, 03 |
| KPI-05 | 불량 판정률 | NG ÷ (OK + NG) × 100 | InferenceEvent.decision | 오늘 | A-4 (화면에서 계산) | REQ-DASH-02 |
| KPI-06 | 평균 추론 시간 | 결과(InferenceEvent)가 있는 Job의 durations_ms.inference 평균 | InspectionJob.durations_ms / InferenceEvent.recorded_at | 오늘 / 날짜별 | A-4 | REQ-DASH-02 |
| KPI-07 | 불량 유형별 검출 수 | is_valid = True인 DetectionResult를 class_id별로 센 수 | DetectionResult.class_id, label, is_valid / InferenceEvent.recorded_at | 날짜 + 클래스별 | A-6 | REQ-DASH-04 |

KPI와 Mart 컬럼 (05 문서 5-5, 코드 `kimchi/mart.py`)

| KPI | Mart | 컬럼 |
| --- | --- | --- |
| KPI-01 | daily_inspection_summary | `total_count` |
| KPI-02 · 03 · 04 | daily_inspection_summary | `ok_count`, `ng_count`, `unknown_count` |
| KPI-05 | — | Mart에 저장하지 않음. `ok_count`, `ng_count`로 화면(JS)에서 계산 |
| KPI-06 | daily_inspection_summary | `avg_inference_ms` |
| KPI-07 | daily_defect_summary | `class_id`, `label`, `detect_count` |

A-7(AI 모델·AI 서버 운영 현황)은 계산하는 지표가 아니라 AIModel 테이블의 목록·상태와 AI 서버 연결 상태를 그대로 보여주는 화면이라 KPI에 넣지 않는다. (Device 표는 12/10 삭제)

## 3-2. 계산 규칙

- **전체 검사 수의 기준**: 검사 요청(InspectionJob)이 아니라 **검사 결과(InferenceEvent)** 수다. FAILED로 끝난 요청은 결과가 없어서 세지 않는다.
- **불량 판정률의 분모**: OK + NG. UNKNOWN은 정상·불량을 정할 수 없어서 분모에서 뺀다.
- **분모가 0이면**: 0%가 아니라 **N/A**로 표시한다. 예: 오늘 OK·NG가 하나도 없을 때.
- **평균 추론 시간**: FastAPI 모델 추론 시간(`durations_ms.inference`) 기준이다. HTTP 왕복 시간(`ai_http`)과 섞지 않는다. 단위는 ms, 소수 첫째 자리까지 표시. 값이 없으면(그날 결과 없음) 0이 아니라 **`-`**로 표시한다.
- **날짜 기준 시간대**: DB에는 UTC로 저장하고, 통계 날짜는 `recorded_at`을 **한국시간(Asia/Seoul)으로 바꾼 날짜**다. 예: 12/04 01:00(KST) = DB 12/03 16:00(UTC)이지만 12/04 통계에 들어간다.
- **"오늘"의 범위**: 한국시간 00:00:00 ~ 23:59:59.
- **제품 수와 검출 이물 수를 섞지 않기**: 사진 1장에 이물 3개면 불량 판정은 1건(KPI-03), 검출 이물은 3개(KPI-07)다.
- **불량 유형별 검출 수는 기준 통과 검출만**: is_valid = False(신뢰도 < threshold)인 검출은 UNKNOWN의 근거로만 쓰고 KPI-07에는 세지 않는다.
- **실제 데이터가 없을 때**: A-4는 수 0, 불량 판정률 N/A, 평균 추론 시간 `-`로 표시한다. A-5·A-6은 흐린 예시 막대와 안내 문구만 그리고 가짜 숫자는 쓰지 않는다. 화면 확인용 가짜 데이터는 `sample_demo.py`(김성섭)로 개발 DB에만 넣고, 끝나면 지운다 (운영 DB에 넣지 않음).

## 3-3. 계산 예시

오늘 결과가 아래와 같다고 할 때 (threshold 0.5)

| 결과 | 판정 | 검출 (신뢰도) |
| --- | --- | --- |
| E001 | NG | 나뭇잎·종이류 0.92, 플라스틱·돌·금속류 0.81, 병해·갈변 0.34 |
| E002 | OK | 없음 |
| E003 | UNKNOWN | 병해·갈변 0.40 |
| E004 | NG | 플라스틱·돌·금속류 0.77 |
| (J004) | 결과 없음 | FastAPI 연결 실패 → Job FAILED |

| KPI | 값 | 계산 |
| --- | --- | --- |
| 전체 검사 수 | 4 | 결과 E001~E004 |
| 정상 / 불량 / 판정불가 | 1 / 2 / 1 | |
| 불량 판정률 | 66.7% | 2 ÷ (1 + 2) × 100 |
| 불량 유형별 검출 수 | 나뭇잎·종이류 1, 플라스틱·돌·금속류 2 | 기준 미만인 병해·갈변 0.34, 0.40은 제외 |

## 3-4. 팀에서 정해야 할 것

- [ ] **판정불가율**(UNKNOWN ÷ 전체 × 100)과 **작업 실패율**(FAILED ÷ 전체 요청 × 100)도 A-4에 보여줄지 => 초안은 홀딩
- [ ] ~~**오판 신고 수**(InferenceFeedback 건수)를 관리자 화면에 보여줄지 (지금은 Step 1 요구사항에 없음) => 초안은 홀딩~~ (2026-12-04 feedback 삭제)

### 수정 내역

| 번호  | 수정 위치 | 수정 내용 | 수정 이유 | 수정일 | 작성자 |
| --- | --- | --- | --- | --- | --- |
| 1   | 3-4 | "오판 신고 수" 취소선 처리 | feedback 삭제 때 남아 있던 항목 | 2026-12-07 | 권지현 |
| 2   | 3-2 날짜 기준 시간대 | "DB와 통계 모두 한국시간" → "DB는 UTC 저장, 통계 날짜는 한국시간으로 변환" | `USE_TZ = True`라 DB에는 UTC로 저장됨. 코드(`mart.py`)도 한국시간 날짜로 바꿔서 집계함 | 2026-12-07 | 권지현 |
| 3   | 3-1 KPI-05, KPI-06 | KPI-05 "화면에서 계산" 표시, KPI-06 기준을 "결과가 있는 Job, 날짜는 recorded_at"으로 변경, 집계 단위에 날짜별 추가 | 현재 코드(`mart.py`): 불량 판정률은 Mart에 없고, 평균 추론 시간은 결과 기록 시간 기준 날짜별로 계산 | 2026-12-07 | 권지현 |
| 4   | 3-1 | KPI와 Mart 컬럼 대응표 추가 | KPI가 어느 Mart 컬럼으로 나오는지 05 문서·코드와 연결 | 2026-12-07 | 권지현 |
| 5   | 3-3 | 계산 예시의 클래스 이름을 02 클래스표와 맞춤 | 예시 이름(나뭇잎, 플라스틱, 갈변)이 클래스표와 달랐음 | 2026-12-07 | 권지현 |
| 6   | 3-2 | 평균 추론 시간이 없으면 `-`, "실제 데이터가 없을 때"를 실제 화면(0·N/A·`-`, 예시 막대)과 `sample_demo.py` 사용으로 변경 | 12/9~12/10 화면 코드(f6ed016)와 맞춤. 예전 문장("A-4는 가상 데이터로 표시")은 화면과 달랐음 | 2026-12-10 | 권지현 |
| 7   | 3-1 A-7 설명 | A-7에서 Device 테이블 빼고 "AIModel + AI 서버 연결 상태"로 | 12/10 Device 삭제 (2e0838f) | 2026-12-14 | 권지현 |
