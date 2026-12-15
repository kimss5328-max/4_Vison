# Step 4. 개념적 ERD

컬럼과 자료형은 아직 정하지 않고, 따로 관리할 대상(엔티티)과 그 연결만 정한다.
기준 문서: `01_요구사항정의서_화면설계서.md`, `02_데이터정의서.md`

## 4-1. 엔티티 도출표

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

## 4-2. 개념 ERD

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

## 4-3. 한 문장 설명

작업자가 PC 폴더의 이미지를 올리고 검사를 요청하면, AI 모델이 추론해서 검사 결과와 검출 이물을 저장하고, 관리자는 결과를 날짜별·불량 유형별로 집계해서 본다.

### 수정 내역

| 번호 | 수정 위치 | 수정 내용 | 수정 이유 | 수정일 | 작성자 |
| --- | --- | --- | --- | --- | --- |
| 1 | 4-2 개념 ERD | Data Mart 이름 `mart_daily` → `daily_inspection_summary`, `mart_defect_type` → `daily_defect_summary` | 03 KPI정의서·05 논리ERD에서 확정한 Mart 이름과 맞춤 (이름 규칙 통일) | 2026-12-07 | 권지현 |
| 2 | 4-1 엔티티 도출표, 4-2, 4-3 | InferenceFeedback 행 취소선, 개념 ERD의 오판 신고 노드·연결선과 4-3의 신고 문장 삭제 | feedback 삭제 (2026-12-04 결정, 02·05·06에는 이미 반영됨) | 2026-12-07 | 권지현 |
| 3 | 4-2 개념 ERD, 4-3 | Device ↔ UploadedImage 연결선 추가, "Device는 연결하지 않는다" 설명 변경, 4-3 문장에 장치 추가 | 05·06에서 Device ↔ UploadedImage 1:N 연결 확정 (김성섭) | 2026-12-07 | 권지현 |
| 4 | 4-1, 4-2 개념 ERD, 4-3 | Device 행 취소선, 개념 ERD의 Device 노드를 주석(`%%`)으로, 4-3 문장에서 장치 삭제 | 12/10 Device 삭제 (2e0838f, migration 0010) | 2026-12-14 | 권지현 |
