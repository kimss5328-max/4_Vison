# 04. API 명세서

김치 이물 검사 · 4조 · **최종 산출물** · 기준일 2026-12-30 · 기준 코드 `feature/edge16-pi-api` 00a29a0 (12/15 a2eb236 이후 10회차·16회차 반영)

화면 기능에서 엔드포인트를 세고, 요청·응답 JSON과 상태 코드, 화면 → JS → API 연결을 정한다.

- 이 문서는 아래 원래 문서의 내용을 **옮기기만** 했다 (내용 변경 없음). 원래 문서는 `docs/작업문서/`에 그대로 있고, 버전은 Git 커밋으로 관리한다.
- 원래 문서: `08_API명세서.md`
- 🟨 <mark>📷 이미지 첨부</mark> (노란 칸) = 캡처를 넣을 자리. 김치 사진(NDA)은 흐리게 가리고, 토큰·쿠키·비밀번호가 보이는 캡처는 넣지 않는다. 이미지는 `docs/images/`에 둔다.

## 목차

1. [수정 내역](#수정-내역)
2. [0. 인증·API 결정 사항 (12/7·12/8, 김주한·이동윤 협의)](#0-인증api-결정-사항-127128-김주한이동윤-협의)
3. [1. 화면 기능 개수와 파이프라인 근거](#1-화면-기능-개수와-파이프라인-근거)
4. [2. 함수 · 엔드포인트 · path 목록](#2-함수--엔드포인트--path-목록)
5. [3. 클래스로 묶는 함수](#3-클래스로-묶는-함수)
6. [4. 모델 · Serializer](#4-모델--serializer)
7. [5. 요청 · 응답 JSON과 상태 코드](#5-요청--응답-json과-상태-코드)
8. [6. 화면 → JS → API 연결](#6-화면--js--api-연결)
9. [7. FastAPI 상세 (ai_service)](#7-fastapi-상세-ai_service)
10. [8. 검수 체크리스트](#8-검수-체크리스트)
11. [부록. 김주한 님 문서(인증·인가 표)에 맞출 내용](#부록-김주한-님-문서인증인가-표에-맞출-내용)

---

## 수정 내역

원래 문서들의 수정 내역을 날짜순으로 합쳤다 (같은 날은 원래 문서 순서).

| 날짜 | 원래 문서 | 번호·버전 | 수정 내용 | 수정 이유 | 작성자 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-04 | 08 API 명세서 | v0.1 | 초안 (엔드포인트 10개 + FastAPI 2개) | — | 김도은 |
| 2026-12-04 | 08 API 명세서 | v0.2 | feedback 삭제, 00 수정본 흐름 반영, 05 Mart 기준 통계 응답, README 구현 API·오류 형식 반영, 로그인·로그아웃 JSON 함수로 변경, 회원가입 비밀번호 1개, 화면 id → JS 연결 규칙 | — | 김도은 |
| 2026-12-04 | 08 API 명세서 | v0.3 | 수업 순서(①~⑤)로 재구성: 화면 기능 개수·파이프라인 근거 추가, 클래스 묶기 추가, 함수별 모델·Serializer 표와 `LoginSerializer` 추가, 상태 코드 요약 표 추가. 저장하지 않는 `image_size`·`durations_ms`를 `inspect` 응답에서 삭제 | — | 김도은 |
| 2026-12-07 | 08 API 명세서 | v0.4 | 문서 이름 규칙 적용: 상단에 이름 규칙 표 추가, No 1~11 → API ID(API-01~API-11), FastAPI F1·F2 → AI-01·AI-02(기능 ID F-000과 겹치지 않게), 2절 표에 기능 ID 열 추가, 페이지 제목에 화면 ID(SCR-001·SCR-002), `class_all`에 U-11 부여, 본문의 "n번" 참조를 API ID로 변경 | — | 권지현 |
| 2026-12-08 | 08 API 명세서 | v0.5 | **인증·API 결정 반영** (`api_spec_values_20261207.md`): 0절 결정 사항 신설(A안 세션+JWT, 10분 유지, JWT 주소, 로그인 실패 통일, U-6-1, health·predict 로그인 등), API-12 `token`·API-13 `token_refresh` 추가(엔드포인트 13개·path 12개), 5-0 인증 방식 표, 공통 오류에 405·409 `DUPLICATE_REQUEST` 추가, API-02 확장자·장치(🟡), API-03 본인 것만, API-04 `request_id`·409·주의 사항, API-09 DB 바로 집계·기간 규칙, 7절 FastAPI 설정(CONF_MIN 0.10, IMGSZ 1920, lock, mode·device, image_size), 예시 클래스 이름을 02 클래스표로, 상태 ⬜ → ✅(코드 구현 반영), 6절에 U-6-1·`pw_toggle_btn`·`result_text`, 체크리스트를 남은 결정으로 갱신, 코드 확인 목록·부록(김주한 님 문서 맞출 내용) 추가. 끝난 "다른 문서에서 같이 고칠 곳" 표 삭제 | — | 결정: 김주한·이동윤 / 정리: 권지현 |
| 2026-12-08 | 08 API 명세서 | v0.5.1 | STEP 01 화면 확인 반영: U-9 `folder_open`(업로드)과 U-1 `main_img`(표시) 나눔(1절·API-02·6-1·6-2), 6-2에 `user_id`·`user_pw` → `username`·`password` 매핑, 체크리스트 9·11번 결정 | — | 권지현 |
| 2026-12-09 | 08 API 명세서 | v0.6 | **모델 개선 결과**: 0절 판정 기준 확정(병해·갈변 0.20 / 나머지 0.50, `.env`), 서비스 모델 `kimchi_yolo_v4_1s`(v4.1 평가셋 병해 F1 .594), AI timeout 5초 유지(PC2 GPU 약 14ms / CPU 약 140ms), API-04 판정 기준, 7절 가중치·`MODEL_KEY`, 체크리스트 7·13 결정, 코드 확인 표 추론 시간. **화면 결과**: 1절 A-1·A-2 삭제·A-3 "작업자 페이지"·목록 선택 시 저장 결과 표시, API-04 3번 메모, API-09 화면 30일 요청·검사한 날 최근 7일·예시 모양 메모, 6-2·6-3을 실제 코드 함수로 다시 씀((제안) 뗌), 체크리스트 11 | — | 결정: 김도은(모델)·전원 / 정리: 권지현 |
| 2026-12-09 | 08 API 명세서 | v0.6.1 | 문서 일관성 확인: 기준 문서 07 v1.4·06 실행검증 추가, 0절·API-02·코드 확인 표의 장치를 ✅(07 v1.4 반영)로, 공통 오류 표에 400 `DEVICE_NOT_REGISTERED` 추가, API-02 화면 동작을 12/9 코드로, API-04 예시의 병해 0.34 → 0.15 (새 기준 0.20에서도 기준 미만이 되게), 6-1 예시 코드 이름을 실제 코드(`selectedImageId`, `crypto.randomUUID()`)와 맞춤 | — | 권지현 |
| 2026-12-10 | 08 API 명세서 | v0.6.2 | 기준일 12/10 정리: 새 모델(v4_1s) 테스트 결과 제외 — 0절 AI timeout·AI-01 추론 시간은 12/8 v4_1 측정값으로, 판정 기준 절의 12/9 PC1 실행 결과 문장 삭제. 서비스 모델·가중치·`MODEL_KEY` 설정은 그대로 | — | 권지현 |
| 2026-12-10 | 08 API 명세서 | v0.7 | 12/10 코드(`feature/drf-setup` df0ea9b) 확인: 세션 10분·API-10·11 로그인 권한 ✅, `.env.example` 판정 기준·장치 ✅ / `DB_*` 없음 ⚠, `docker-compose.yml` 비밀번호 ⚠ 그대로. API-09에 화면 오류 처리·N/A·`-`·A-7 묶음, 6-3 `logout`·`ops_status`·`stats_msg` 동작 추가. 코드 확인 표의 추론 시간은 12/8 v4_1 값 | — | 권지현 |
| 2026-12-14 | 08 API 명세서 | v0.8 | 12/14 코드(`feature/drf-setup` da22e7e) 확인: **12/10** Device 삭제(0절·API-02·API-09·4절·공통 오류·6-3, `DEVICE_NOT_REGISTERED` 취소선), 삭제 규칙 PROTECT·예전 모델 INACTIVE(0절·체크리스트 16), `ko-kr`(공통 오류·체크리스트 15), API-03 `?page=`·`PAGE_NOT_FOUND`, Signup 비밀번호 255, S-3 `latest_success_event()`, PENDING 남지 않게(API-04 6번), Mart는 Silver를 읽고 V8·V9로 화면 숫자와 비교, API-12·13 ⬜ → ✅ / **12/14** U-5 페이지 이동 화면(1절·API-02·API-03·6-2, id 4개), V-4 JWT 로그아웃 안내 [보류], AI 서버 `KIMCHI_MODEL_PATH` 필수·응답 `mode`·500 `INFERENCE_FAILED`(7절), 그 밖의 요청 오류 502, 응답 예시 `kimchi_yolo_v4_1s`, 코드 확인 표에 README·`.env.example` `DEVICE_CODE` ⚠ | — | 권지현 |
| 2026-12-15 | 08 API 명세서 | v0.9 | **12/15 최종 점검 뒤 코드(a2eb236) 반영**: 첫 주소 `/` → `/inspector/`(API-01), 업로드 사진 선택·`folder_name` `upload` 고정·서버 중복 확인 `skipped`·`skipped_names`·전부 건너뛰면 200(1절·2절·요약·API-02·6-1·6-2), `class_all.below_threshold`와 판정별 문구(API-04), 409와 저장된 결과 순서(API-04 4번), 예전 refresh 재사용(API-13), 6-2 `img_search`·`img_prev`·`img_next`·`ai_btn`·`class_list`, 6-3 A-7 ACTIVE만·막대 툴팁, AI-01 같은 클래스 포함 박스 정리(김도은 v0.5.2 내용 옮김), 코드 확인 표 A-1·A-2·`.env.example`·README ✅. 12/15 오전 v0.5 바탕으로 덮어써진 파일(4c475f1·1b5a00f)을 v0.8로 되돌린 뒤 합침 — 두 커밋의 내용(`mode`·`KIMCHI_MODEL_PATH`·`CONTAIN_RATIO`)은 v0.8에 있거나 이번에 옮김 | — | 권지현 (API 대조: 52개 요청) |
| 2026-12-16 | 08 API 명세서 | v0.9.1 | API-04 CPU 5초 항목 해소(#13), 더미 결과 저장 재현 근거, 7절 Django 대기 시간(health 2초), 오류 표에 원래 code가 붙는 메시지(400 NOT_IMAGE·FILE_REQUIRED, 422)·health 504 행, 체크리스트 #14 갱신 | 12/15 `4c475f1`이 실수로 예전 v0.5를 올려 김주한 수정 일부가 빠짐 → 다시 반영 | 김주한 |
| 2026-12-17 | 08 API 명세서 | v0.10 | **10회차 비동기 반영** (코드 `feature/drf-setup` 0b00cf3·4a937e4): API-04 `inspect`를 202 접수로(처리 순서·응답·요약), API-14 `inspect_status` 상태 조회·API-15 Django `/health/` 추가(엔드포인트 15개·path 14개), 공통 오류에 503 `QUEUE_UNAVAILABLE`·404 `JOB_NOT_FOUND`, 상태 조회 실패 본문 `INSPECT_FAILED`·`RESULT_MISSING`, AI-01 `X-Job-Id` 헤더, 7절 동시 처리(worker 2개·AI lock)와 CPU 실행, 6-2 `job_state`·`recheck_btn`·`waitForResult()` | 12/16 비동기 전환·12/17 로그 연결(김주한 인수인계 4절) | 권지현 (김주한 대신) |
| --- | --- | --- | --- | --- | --- |
| 2026-12-30 | 04 API 명세서 | 16회차 | AI 서버를 Jetson으로 옮김(API 모양 그대로, Worker 주소만 변경). 카메라 사진은 API-02 재사용(`folder_name` `camera`). Pi용 API-16 `recent_jobs` 최근 검사 결과 추가(이동윤 구현). 장치 API CAM-01·CAM-02(Windows 촬영 서버, Django 밖) 추가. 6-2에 `camera_btn`·`camera_msg` 추가 | 16-01 Jetson 배포, 16-02 Pi 신호등, 16-03 카메라 연동 | 정리: 권지현 / 자료: 이동윤(API-16), 권지현(CAM-01·02, 화면 연결) |
| 2026-12-31 | 04 API 명세서 | 16-4 | [API-09] Gold 우선 읽기, 응답 `source`·`gold` 추가, `?source=db` | 교안 16-4 대시보드 연동 | 정리: 권지현 / 자료: 권지현 |

---

> **검수 요청**: 각 절을 읽고 맨 아래 "검수 체크리스트"에 ✅나 의견을 적어 주세요. (제안)이라고 표시된 이름과 경로는 확정 전입니다.
> 표시: ✅ 결정·구현 / 🟡 제안(확정 전) / [보류] / [미정] / [확인 필요] / ⚠ 주의
- 기준 문서
  - `00_UI기능_함수_경로_설계서.md`: UI 요소 이름, 기능별 동작 흐름
  - `01_요구사항정의서_화면설계서.md`: REQ ID, 화면 번호 U-1~11·U-6-1, A-1~8
  - `02_데이터정의서.md`: 모델·컬럼, 클래스표(`dataset.yaml`)
  - `05_논리ERD_DataMart설계서.md`: Mart 2종 / `07_DB설계기준선.md` v1.6 (12/14, Device 삭제·Mart가 Silver 읽기)
  - `06_실행검증및연결도.md`: 실행 검증 결과, 기능별 파이프라인 (12/9)
  - `api_spec_values_20261207.md` (12/8 갱신, **김주한·이동윤 협의**): 인증·API 결정 값
  - 코드: ✅ 12/17 `feature/drf-setup` 0b00cf3 (10회차 비동기 f141a62·480ed11·976e0ef, 로그 4a937e4·9e92e69·0b00cf3). 예전: `feature/drf-setup` a2eb236 (12/15 최종 점검 뒤 수정까지: 서버 84ace67, 화면 a2eb236, AI 서버 후처리 8755944, A-1·A-2 f1be852). 예전 기준: da22e7e(12/14), df0ea9b(12/10), 6233053, `feature/ai-service` f366b86
- 작성 순서 (12/4 수업): ① 화면 기능 개수 세기 → ② 함수 = 엔드포인트 = path, 한글 설명 → ③ 클래스 묶기 → ④ 모델·Serializer 필드 → ⑤ 요청·응답 JSON과 상태 코드
- 시간: DB에는 UTC(`TIMESTAMPTZ`)로 저장하고, 응답과 Mart 집계는 한국시간(Asia/Seoul)으로 바꾼다. 예: `2026-12-04T10:15:30+09:00`
- 추론 실패(`feedback`, `fal_btn`, U-3) 기능은 삭제했다.
- 인증·API 결정은 백엔드 개발 담당(이동윤) 결정 기준이다 (12/7 팀 결정).
#### 문서 이름 규칙 (00·01·08 공통)
| 구분 | 형식 | 처음 정하는 문서 | 예시 |
| --- | --- | --- | --- |
| 화면 ID | `SCR-000` | 01 요구사항정의서·화면설계서 1-2 | SCR-001 사용자 페이지 `/inspector/`, SCR-002 관리자 페이지 `/dashboard/` |
| 화면 요소 번호 | 사용자 `U-n`, 관리자 `A-n` | 01 1-2 | U-2 = SCR-001의 ② 추론 버튼 |
| 기능 ID | `F-000` | 01 1-1 C | F-003 AI 검사 시작 |
| 요구사항 ID | `REQ-분류코드-00` | 01 1-1 C | REQ-INS-01 |
| API ID | `API-00` | 08 API 명세서 2절 | API-04 `inspect` |
| 내부 AI API ID | `AI-00` | 08 API 명세서 2절 | AI-01 FastAPI `/predict` |
| KPI ID | `KPI-00` | 03 KPI정의서 | KPI-05 불량 판정률 |
- 한 번 붙인 번호는 바꾸거나 다시 쓰지 않는다. 삭제한 번호는 취소선으로 남긴다.
- 다른 문서는 번호를 새로 만들지 않고 처음 정한 문서의 번호를 참조한다.
---

## 0. 인증·API 결정 사항 (12/7·12/8, 김주한·이동윤 협의)

| 항목 | 결정 내용 |
| --- | --- |
| 인증 방식 | ✅ **A안** — 화면은 **세션**, API·Jetson(장치)은 **JWT**. 둘 다 허용. 장치는 지금 쓰지 않음 (12/10 Device 삭제), JWT는 API·Postman 확인용으로 남김 |
| 로그인 유지 시간 | ✅ **마지막 요청 후 10분 동안 요청이 없으면 로그아웃** (요청마다 연장)<br>세션: `SESSION_COOKIE_AGE=600`, `SESSION_SAVE_EVERY_REQUEST=True`<br>JWT: access 5분, refresh 10분, `ROTATE_REFRESH_TOKENS=True` (access 만료 401 → 재발급, 10분 무요청이면 refresh도 만료 → 다시 로그인) |
| JWT 토큰 주소 | ✅ **accounts 앱 신설** — `POST /api/accounts/token/`(발급), `POST /api/accounts/token/refresh/`(재발급) 2개만. User는 `kimchi.User` 그대로, 회원가입·세션 로그인·권한은 kimchi 기존 코드 |
| JWT 로그아웃 | ✅ 클라이언트가 토큰을 지우기만 함 (서버 API·blacklist 없음). JWT로 API-07을 부를 때 "토큰은 서버에서 끊지 않는다"고 알려 주는 응답(V-4)은 **[보류] 12/14** — 장치를 쓰지 않아 코드에 주석으로만 둠 (이동윤) |
| 토큰 발급 응답 | ✅ 세션 로그인과 맞춤 — 200 `{access, refresh, username, is_director}`. `is_director`는 **본문에만**, 토큰 안(claim)에는 넣지 않음 (권한 변경이 바로 반영되도록 DB 조회) / 재발급 응답은 `{access, refresh}` |
| 토큰 오류 | ✅ 토큰 없음·만료·변조는 공통 오류 **401 `LOGIN_REQUIRED`** |
| 로그인 실패 | ✅ **401 `LOGIN_FAILED`** "아이디 또는 비밀번호가 틀렸습니다" 하나로 통일. 아이디 없음과 비밀번호 틀림을 나누지 않음 (계정 존재 여부 노출 방지). 세션·JWT 공통 |
| 아이디 중복 | ✅ **409 `USERNAME_TAKEN`** — 저장 전 조회 + 동시 가입(DB UNIQUE 위반)도 409 |
| 사용자 표시 (U-6-1) | ✅ **아이디 + 권한** (예: `worker01 (작업자)`) + **로그아웃 버튼** |
| 로그아웃 시 장비 동작 | ✅ 촬영 즉시 정지 + 컨베이어 정지 (장비 쪽 처리) / 재개 방법 [보류] |
| 권한 변경 테스트 | ✅ 작업자 로그인 → `/admin/`에서 `is_director=True` → 다시 로그인 없이 새로고침 → `admin_btn` 표시·통계 200 확인 → 원래대로 |
| health·predict 권한 | ✅ **로그인한 사람만** (API-10·11). 비로그인 401 `LOGIN_REQUIRED` |
| me/ API | ✅ 만들지 않음 (로그인 응답에 `username`·`is_director` 포함) |
| 장비 계정 | [보류] Jetson 전용 계정·FK 구조 |
| 판정 기준 (threshold) | ✅ **병해·갈변(class 5) 0.20 / 나머지 0.50**, UNKNOWN = 신뢰도 0.10 이상 ~ 기준값 미만만 있을 때. 기준값은 `.env`로 바꿀 수 있게 (12/9 합의, 실험이 계속 중이라 값은 바뀔 수 있음) — 근거 아래 "서비스 모델" |
| 서비스 모델 | ✅ **`kimchi_yolo_v4_1s`** (12/9, 김도은 실험). v4.1 평가셋(옛 평가셋에서 빠진 병해 53개를 2명이 확인해 채움, 병해 82 → 135)에서 v4_1s 병해 F1 **.594** > v4_1 .500 > 예전 final_best .294. 기존 평가셋(해시 228f10abb324)은 유지 |
| AI timeout | ✅ **5초 유지** — 12/8 v4_1 추론 GPU 13.0~13.2ms, 클라우드 CPU 465~749ms (김주한). Jetson은 장비 없어 측정 못 함 |
| ~~장치 (업로드)~~ | ~~PC 고정 `DEVICE_CODE`로 장치를 찾아 저장, 없으면 400 `DEVICE_NOT_REGISTERED`~~ → **12/10 Device 표 삭제** (이미지는 PC에서 받는 것으로 설계, migration 0010). 업로드는 장치 없이 저장 |
| 삭제 규칙 | ✅ 12/10 — 사용자·이미지·AI 모델은 **PROTECT**(검사 기록이 있으면 삭제 불가), 검사 요청 → 결과 → 검출 이물은 **CASCADE**(한 세트로 같이 삭제) (migration 0010) |
| 예전 모델 | ✅ 12/10 — `kimchi_yolo_v1`은 지우지 않고 **INACTIVE** (migration 0011). ACTIVE는 서비스 모델 하나만 |
| 이미지 목록 페이지 | ✅ 12/10 API (`?page=`, 20장씩, 이동윤) / 12/14 화면 U-5 이전·다음 (권지현) |
| 오류 메시지 언어 | ✅ 12/10 `LANGUAGE_CODE = 'ko-kr'` — 입력 검수 오류가 한국어로 나옴 |

### 16회차 결정 (12/30)

| 결정 | 내용 | 이유 |
| --- | --- | --- |
| AI 서버 위치 (12/30) | Jetson의 FastAPI(`team-edge-ai:onnx`, ONNX Runtime CPU). Worker의 `AI_SERVICE_URL`만 `http://<JETSON_IP>:8001`로 바꿈. AI-01·AI-02 요청·응답 형식은 그대로 | PC와 Jetson 검출 결과가 같음(이물 6개·정상 0개), Jetson 추론 평균 699ms로 대기 시간 5초 안 |
| 카메라 사진 입력 (12/30) | 새 Django API를 만들지 않고 **API-02 업로드를 재사용**한다. 검사 화면 버튼이 Windows 촬영 서버(CAM-02)에서 사진을 받아 API-02 → API-04로 보낸다 | DB·Worker를 고치지 않아도 된다. 교안 16-03 3-4의 "기존 프로젝트의 이미지 저장소 재사용" |
| Pi 조회 (12/30) | Pi는 API-16을 1초마다 읽기만 한다. 로그인 대신 조회 전용 토큰 `PI_READ_TOKEN` | Pi는 세션 로그인을 할 수 없다. DB는 바꾸지 않는다 |

---

## 1. 화면 기능 개수와 파이프라인 근거

**기준 (파이프라인)**: 화면에서 눌렀을 때 **서버에서 처리되거나 화면(페이지)이 바뀌면** 기능 1개. 받은 결과를 **표시만** 하거나 같은 페이지 안에서 영역만 바꾸면 기능이 아니다.

### 사용자 페이지 `/inspector/` (SCR-001)

| 화면 번호 | UI 요소 | 서버 처리 / 페이지 이동 | 기능 (함수) | 근거 |
| --- | --- | --- | --- | --- |
| — | 페이지 열기 | ✅ | `inspector` | HTML 화면을 받아 온다 |
| U-9 | `folder_open` (이미지 업로드) | ✅ | `upload_images` | 고른 사진을 서버에 저장한다 (사진 선택 + 자동 저장. 12/15 폴더 선택 → 사진 선택) |
| U-1 | `main_img` | ❌ | — | 폴더 첫 이미지 또는 목록에서 고른 이미지를 표시만 한다 |
| U-5 | `img_list` (페이지 열 때) | ✅ | `image_list` | 저장된 목록을 DB에서 조회한다 (12/14부터 `?page=`로 20장씩) |
| U-5 | `page_prev`, `page_next` (12/14) | ✅ | (`image_list` 재사용) | 다른 페이지 목록을 DB에서 조회한다. 함수는 이미 있으므로 새로 세지 않는다 |
| U-5 | `img_count`, `page_info` (12/14) | ❌ | — | 응답의 `count`, `page`·`total_pages`를 표시만 한다 |
| U-5 | `img_list` 항목 선택 | ❌ (검사한 이미지면 `inspect` 재사용) | — | 고른 이미지를 표시한다. 검사한 이미지면 `inspect`를 다시 불러 저장된 결과(200)를 표시 (12/9). 새 함수는 없다 |
| U-2 | `ai_btn` | ✅ | `inspect` | 추론하고 결과를 DB에 저장한다 |
| U-4 | `ai_img` | ❌ | — | `inspect` 응답으로 박스를 그리기만 한다 |
| U-7 | `class_list` | ❌ | — | `inspect` 응답을 표시만 한다 |
| U-11 | `class_all` | ❌ | — | `inspect` 응답을 표시만 한다 |
| U-8 | `result_text` (판정 결과) | ❌ | — | `inspect` 응답을 표시만 한다 |
| U-6 | `reg_account` | ✅ | `signup` | 회원 정보를 DB에 저장한다 |
| U-6 | `login` | ✅ | `login_view` | DB와 비교해 로그인 상태를 만든다 |
| U-6 | `pw_toggle_btn` (제안) | ❌ | — | 비밀번호 보이기·숨기기만 한다 |
| U-6-1 | `user_info` (제안) | ❌ | — | 로그인 응답의 아이디·권한을 표시만 한다 |
| U-6-1 | `logout` (제안) | ✅ | (`logout_view` 재사용) | 로그인 상태를 지운다. A-8과 같은 함수 |
| U-10 | `admin_btn` | ✅ | `dashboard` | 관리자 페이지로 이동한다 |
| ~~U-3~~ | ~~`fal_btn`~~ | — | — | 삭제 |

### 관리자 페이지 `/dashboard/` (SCR-002)

| 화면 번호 | UI 요소 | 서버 처리 / 페이지 이동 | 기능 (함수) | 근거 |
| --- | --- | --- | --- | --- |
| ~~A-1, A-2~~ | ~~`date_btn`, `defect_btn`~~ | — | — | 12/9 삭제 (관리자 페이지는 스크롤 없는 한 화면) |
| A-3 | `user_btn` (글자 "작업자 페이지") | ✅ | (`inspector` 재사용) | 사용자 페이지로 이동. 함수는 이미 있으므로 새로 세지 않는다 |
| A-4~A-7 | 통계 4개 | ✅ | `dashboard_stats` | 한 번 불러서 4곳에 나눠 표시한다 |
| A-8 | `logout` | ✅ | `logout_view` | 로그인 상태를 지운다 |

### 화면이 없는 기능 (API·장치용, 12/7 결정)

| 사용처 | 기능 (함수) | 근거 |
| --- | --- | --- |
| API·Jetson 로그인 | `token` | 아이디·비밀번호로 JWT를 발급한다 |
| API·Jetson 로그인 유지 | `token_refresh` | refresh로 새 access를 발급한다 |

### 결과

| 구분 | 개수 |
| --- | --- |
| 화면 요소 (01 기준) | 사용자 U-1~U-11(U-3 삭제) + U-6-1, 관리자 A-3~A-8 (A-1·A-2 12/9 삭제) |
| **기능 (함수)** | **kimchi 9개**: `inspector`, `upload_images`, `image_list`, `inspect`, `signup`, `login_view`, `dashboard`, `dashboard_stats`, `logout_view` |
| accounts (JWT) | 2개: `token`, `token_refresh` |
| ai_gateway 확인용 | 2개: `health`, `predict` |

---

## 2. 함수 · 엔드포인트 · path 목록

**규칙: 함수 1개 = 엔드포인트 1개 = urls.py path 1개.** 엔드포인트 16개 = kimchi 12개 + accounts 2개 + ai_gateway 2개 (12/16 API-14 `inspect_status`, 12/17 API-15 `health`, 12/30 API-16 `recent_jobs` 추가). Windows 촬영 서버 CAM-01·CAM-02는 Django 밖이라 세지 않는다 (7-1절).

> `한글 설명` 열은 AI가 쓴 비교용 초안이다. 수업 규칙(생성형 AI 사용 X)에 따라 팀원이 직접 다시 쓰고, 빠진 처리가 없는지만 이 초안과 비교한다.

| API ID | 기능 ID | 상태 | 함수 | 한글 설명 (팀이 직접 다시 쓰기) | URL | 메서드 | 권한 | 요구사항 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| API-01 | — | ✅ | `inspector` | 사용자 페이지 HTML을 보여준다 | `/inspector/` | GET | 누구나 | REQ-AUTH-04 |
| API-02 | F-006 (제안) | ✅ | `upload_images` | 고른 이미지를 저장하고 목록을 돌려준다. 이미 올린 파일명은 건너뛴다 (12/15) | `/inspector/images/` | POST | 로그인 | REQ-IMG-01 |
| API-03 | F-004 | ✅ | `image_list` | 로그인한 사용자가 올린 이미지 목록과 추론 여부를 돌려준다. `?page=`가 있으면 20장씩 (12/10) | `/inspector/images/` | GET | 로그인 | REQ-IMG-02 |
| API-04 | F-003 | ✅ | `inspect` | 검사 요청을 접수해 대기열에 넣고 `job_id`를 202로 바로 돌려준다 (12/16 비동기). 이미 추론한 이미지면 저장된 결과를 200으로 돌려준다 | `/inspector/inspect/` | POST | 로그인 | REQ-INS-01~04, REQ-CLS-01 |
| API-14 | F-003 | ✅ | `inspect_status` | 검사 진행 상태를 돌려준다. 끝났으면 결과(SUCCESS) 또는 실패(FAILED)를 돌려준다 (12/16) | `/inspector/inspect/<job_id>/` | GET | 로그인 (본인 것만) | REQ-INS-01 |
| API-15 | — | ✅ | `health` (kimchi) | Django가 PostgreSQL·Redis에 닿는지 `ok`/`fail`로 돌려준다. 하나라도 안 되면 503. 접속 정보·오류 내용은 응답에 넣지 않는다 (12/17 김도은 a66a93c) | `/health/` | GET | 누구나 (감시 도구용) | 12-2 1절 |
| API-05 | F-001 | ✅ | `signup` | 아이디 중복을 확인하고 작업자로 저장한다 | `/accounts/signup/` | POST | 누구나 | REQ-AUTH-01 |
| API-06 | F-002 | ✅ | `login_view` | 아이디·비밀번호가 맞으면 세션으로 로그인한다 (화면용) | `/accounts/login/` | POST | 누구나 | REQ-AUTH-02 |
| API-07 | F-007 (제안) | ✅ | `logout_view` | 세션 로그아웃한다 (U-6-1, A-8) | `/accounts/logout/` | POST | 로그인 | REQ-AUTH-03 |
| API-08 | — | ✅ | `dashboard` | 관리자에게만 관리자 페이지 HTML을 보여준다 | `/dashboard/` | GET | 관리자 | REQ-AUTH-04, REQ-DASH-01 |
| API-09 | F-005 | ✅ | `dashboard_stats` | 오늘 현황, 날짜별, 불량 유형별 통계와 모델·AI 서버 현황을 돌려준다 (장치는 12/10 삭제) | `/dashboard/stats/` | GET | 관리자 | REQ-DASH-02~05 |
| API-10 | — | ✅ | `health` | AI 서버 연결을 확인한다 (Postman 확인용) | `/api/ai/health/` | GET | **로그인** | — |
| API-11 | — | ✅ | `predict` | 이미지 1장을 AI 서버로 보내 결과를 그대로 돌려준다 (DB 저장 없음, Postman 확인용) | `/api/ai/predict/` | POST | **로그인** | — |
| API-12 | F-002 (API·장치용) | ✅ | `token` | 아이디·비밀번호가 맞으면 JWT(access·refresh)와 아이디·권한을 돌려준다 | `/api/accounts/token/` | POST | 누구나 | REQ-AUTH-02 |
| API-13 | F-002 (API·장치용) | ✅ | `token_refresh` | refresh로 새 access·refresh를 돌려준다 | `/api/accounts/token/refresh/` | POST | 누구나 (refresh 필요) | REQ-AUTH-02 |
| API-16 | — (장치용) | ✅ 12/30 | `recent_jobs` | Raspberry Pi 신호등이 읽는 최근 검사 결과. 최신 10건, `id`·`status`·`decision`만 (이동윤 434d94b) | `/api/jobs/` | GET | 조회 전용 토큰 (`PI_READ_TOKEN`) | REQ-INS (신호등) |

- ✅ 구현됨 (`feature/drf-setup`). API-12·13은 12/8 구현(`accounts` 앱, 061a9e7)
- ✅ API-10·11의 로그인 권한(`IsAuthenticated`)은 코드(`ai_gateway/views.py` `AIHealthView`·`AIPredictView`)에 반영됐다 (12/10 확인, `feature/drf-setup` df0ea9b).
- HTML을 돌려주는 함수는 API-01·API-08 2개, 나머지는 모두 JSON을 돌려준다.

### FastAPI (ai_service · 127.0.0.1:8001) — Django만 호출하는 내부 API

| API ID | 상태 | 함수 | 한글 설명 | URL | 메서드 | 호출하는 곳 |
| --- | --- | --- | --- | --- | --- | --- |
| AI-01 | ✅ 실제 YOLO (`KIMCHI_MODEL_PATH`가 없으면 더미, 12/14) | `predict` | 이미지 1장을 YOLO로 추론해 검출 결과를 돌려준다 | `/predict` | POST | `ai_gateway.services` |
| AI-02 | ✅ | `health` | 서버와 모델이 준비됐는지, 실제 모델인지 더미인지 돌려준다 | `/health` | GET | `ai_gateway.services`, 관리자 통계(A-7) |

브라우저는 FastAPI를 직접 부르지 않는다. 항상 Django를 거친다.

---

## 3. 클래스로 묶는 함수

**기준**: 같은 모델을 다루고, **URL이 같고 메서드(GET/POST)만 다른** 함수끼리 묶는다.

| 클래스 | 묶는 함수 | URL | 이유 |
| --- | --- | --- | --- |
| `ImageView` | `get` = API-03 `image_list`, `post` = API-02 `upload_images` | `/inspector/images/` | 둘 다 UploadedImage를 다루고 URL이 같다 |

```python
class ImageView(APIView):
    def get(self, request):    # 이미지 목록
        ...
    def post(self, request):   # 폴더 이미지 저장
        ...

# urls.py: path 1개로 GET·POST 엔드포인트 2개를 처리
path("inspector/images/", ImageView.as_view()),
```

| 묶지 않는 함수 | 이유 |
| --- | --- |
| `inspect` | POST 하나뿐이다 |
| `signup`, `login_view`, `logout_view` | URL이 3개로 다르고 하는 일이 다르다 (저장 / 확인 / 삭제). `views.py`에 모아 두기만 한다 |
| `inspector`, `dashboard`, `dashboard_stats` | HTML 화면과 JSON 통계로 성격이 다르다 |
| `health`, `predict` | 이미 구현됐고 URL이 다르다 |
| `token`, `token_refresh` | simplejwt 클래스(`TokenObtainPairView`, `TokenRefreshView`)를 각각 쓴다. `token`만 응답에 아이디·권한을 붙이려고 클래스 1개를 상속해 만든다 (`accounts/serializers.py`·`views.py`에 1개씩) |

**개수 정리**: 함수(메서드) 13개 = 엔드포인트 13개, urls.py path **12개** (`ImageView`가 path 1개로 2개를 처리).

---

## 4. 모델 · Serializer

### 함수별로 쓰는 모델과 Serializer

| API ID | 함수 | 모델 | 입력 Serializer | 출력 Serializer |
| --- | --- | --- | --- | --- |
| API-01 | `inspector` | 없음 | 없음 | 없음 (HTML) |
| API-02 | `upload_images` | UploadedImage (~~+ Device~~ 12/10 삭제) | 없음 (파일은 views에서 확인) | `UploadedImageSerializer` |
| API-03 | `image_list` | UploadedImage, InferenceEvent(판정만) | 없음 | `UploadedImageSerializer` |
| API-04 | `inspect` | UploadedImage, InspectionJob, InferenceEvent, DetectionResult, AIModel | `InspectRequestSerializer` | `InferenceEventSerializer` (+ `DetectionResultSerializer`) |
| API-05 | `signup` | User | `SignupSerializer` | 없음 (dict) |
| API-06 | `login_view` | User | `LoginSerializer` | 없음 (dict) |
| API-07 | `logout_view` | 없음 | 없음 | 없음 |
| API-08 | `dashboard` | 없음 | 없음 | 없음 (HTML) |
| API-09 | `dashboard_stats` | InferenceEvent, DetectionResult, InspectionJob, AIModel (~~Device~~ 12/10 삭제) | 없음 (날짜는 views에서 확인) | `AIModelSerializer` (~~`DeviceSerializer`~~ 12/10 삭제) |
| API-12 | `token` | User | 토큰 발급 Serializer (simplejwt 상속, 클래스명 이동윤 확정) | 없음 (dict) |
| API-13 | `token_refresh` | 없음 | simplejwt 기본 | 없음 (dict) |

### Serializer 필드

| Serializer | 모델 | fields | 비고 |
| --- | --- | --- | --- |
| `UploadedImageSerializer` | UploadedImage | `id`, `folder_name`, `original_name`, `file_path`, `uploaded_at`, `decision` | `decision`은 모델 컬럼이 아니다. 마지막 성공 추론의 판정을 `SerializerMethodField`로 가져오고, 없으면 null. 조회는 `UploadedImage.latest_success_event()` 한 곳에서 (12/10 S-3, API-04 3번과 같은 함수) |
| `InspectRequestSerializer` | (모델 없음) | `image_id`, `request_id` (선택) | 입력 검수용 |
| `DetectionResultSerializer` | DetectionResult | `class_id`, `label`, `confidence`, `box`, `is_valid` | |
| `InferenceEventSerializer` | InferenceEvent | `event_id`, `decision`, `threshold`, `recorded_at`, `detections` | `detections` = `DetectionResultSerializer(many=True)` |
| `SignupSerializer` | (User 저장용) | `username`, `password` | 12/10부터 `LoginSerializer`를 상속 (필드 같음). `username` 최대 150자, `password` 최대 255자(DB와 같게, 12/10)·`write_only`. ⚠ 비밀번호 규칙(`validate_password`)을 부르지 않아 `1`도 가입됨 [미정] |
| `LoginSerializer` | (모델 없음) | `username`, `password` | 입력 검수용, `password`는 `write_only`·최대 255자 (12/10) |
| 토큰 발급 Serializer | (User) | 입력 `username`, `password` / 응답 `access`, `refresh`, `username`, `is_director` | `is_director`는 응답 본문에만 넣고 토큰 claim에는 넣지 않음 |
| `AIModelSerializer` | AIModel | `model_key`, `version`, `status` | |
| ~~`DeviceSerializer`~~ | ~~Device~~ | — | 12/10 Device 삭제로 주석 처리 |

- `fields`에는 필요한 필드만 적는다. `__all__`은 쓰지 않는다.
- Serializer는 **자료형·형식만 검수**한다. 권한 없음, 중복, 이미지 없음 같은 에러 처리는 views에서 한다.
- DB에 없는 응답 값(`class_list`, `class_all`, `already_inspected`, 통계)은 views에서 계산해 dict로 붙인다.

---

## 5. 요청 · 응답 JSON과 상태 코드

### 5-0. 인증 방식 (A안)

| 구분 | 화면 (브라우저) | API · Jetson |
| --- | --- | --- |
| 방식 | 세션 (쿠키) | JWT (`Authorization: Bearer <access>`) |
| 로그인 | API-06 `POST /accounts/login/` | API-12 `POST /api/accounts/token/` |
| 유지 | 마지막 요청 후 10분 (`SESSION_COOKIE_AGE=600`, 요청마다 연장) | access 5분, refresh 10분, 재발급(API-13) 때 refresh도 새로 줌 |
| 로그아웃 | API-07 `POST /accounts/logout/` | 클라이언트가 토큰 삭제 (서버 API 없음) |
| POST 헤더 | `X-CSRFToken` 필수 (빠지면 403 `FORBIDDEN`) | 필요 없음 |

- ✅ 세션 유지 시간 10분: `settings.py` `SESSION_COOKIE_AGE = 600`, `SESSION_SAVE_EVERY_REQUEST = True` (12/10 확인).
- 권한(`is_director`)은 요청마다 DB에서 확인한다. 그래서 `/admin/`에서 권한을 바꾸면 다시 로그인하지 않아도 새로고침부터 반영된다.

### 요약

| API ID | 함수 | 요청 | 성공 | 실패 |
| --- | --- | --- | --- | --- |
| API-01 | `inspector` | 없음 | 200 HTML | — |
| API-02 | `upload_images` | form-data `folder_name`, `images` | 201 / 200 전부 건너뜀 (12/15) | 400 `FILE_REQUIRED`·`NOT_IMAGE`·`INVALID_INPUT`, 401 |
| API-03 | `image_list` | `?folder_name=`, `?page=` (둘 다 선택) | 200 | 401, 404 `PAGE_NOT_FOUND` (12/10) |
| API-04 | `inspect` | JSON `image_id`, `request_id`(선택) | **202 접수** `{job_id, status}` / 200 저장된 결과 (12/16) | 400, 401, 404, 409 `DUPLICATE_REQUEST`, 503 `QUEUE_UNAVAILABLE` |
| API-14 | `inspect_status` | path `job_id` | 200 `PENDING`·`RUNNING` / `SUCCESS`(결과) / `FAILED`(오류 본문) | 401, 404 `JOB_NOT_FOUND` |
| API-15 | `health` (kimchi) | 없음 | 200 `{"status": "ok", "db": "ok", "redis": "ok"}` | 503 (`status`·`db`·`redis` 중 `fail`) |
| API-05 | `signup` | JSON `username`, `password` | 201 | 400, 409 `USERNAME_TAKEN` |
| API-06 | `login_view` | JSON `username`, `password` | 200 | 400, 401 `LOGIN_FAILED` |
| API-07 | `logout_view` | 없음 | 200 | 401 |
| API-08 | `dashboard` | 없음 | 200 HTML | 비로그인 → `/inspector/`로 이동, 403 |
| API-09 | `dashboard_stats` | `?start=&end=` (선택, `YYYY-MM-DD`) | 200 | 400, 401, 403 |
| API-10 | `health` | 없음 | 200 | 401, 503 |
| API-11 | `predict` | form-data `file` | 200 | 400, 401, 502·503·504 |
| API-12 | `token` | JSON `username`, `password` | 200 | 400, 401 `LOGIN_FAILED` |
| API-13 | `token_refresh` | JSON `refresh` | 200 | 401 `LOGIN_REQUIRED` |
| --- | --- | --- | --- | --- |
| API-16 | `recent_jobs` (Pi 최근 검사 결과) | GET, 헤더 `Authorization: Bearer <조회 전용 토큰>` | 200 최신순 배열 `[{id, status, decision}]` | 401 (토큰 없음·틀림) |
| CAM-01 | `GET /health` (Windows 촬영 서버) | 없음 | 200 `{"status": "ok", "input": "auto"}` | 연결 안 됨 (서버 꺼짐) |
| CAM-02 | `POST /shoot` (Windows 촬영 서버) | 없음 | 200 `image/jpeg` + 헤더 `X-Sent-File`·`X-Shot-Id` | 500 `{"error": "촬영 실패: …"}` |

### 공통 오류 응답

모든 API의 오류를 같은 형식으로 통일한다.

```json
{"error": {"code": "AI_SERVER_DOWN", "message": "AI 서버에 연결할 수 없습니다"}}
```

| code | HTTP | 상황 | 상태 |
| --- | --- | --- | --- |
| FILE_REQUIRED | 400 | 요청에 파일 없음 | ✅ |
| INVALID_INPUT | 400 | 입력 형식이 틀림, 빈 값 (Serializer 검수 실패), 기간 오류 | ✅ |
| NOT_IMAGE | 400 | 이미지가 아닌 파일 (jpg·jpeg·png·bmp만 허용) | ✅ |
| LOGIN_REQUIRED | 401 | 로그인 안 함, 토큰 없음·만료·변조 | ✅ (JWT 변조 토큰 401은 12/15 API 대조로 확인) |
| LOGIN_FAILED | 401 | 아이디 또는 비밀번호가 틀림 (하나로 통일) | ✅ |
| FORBIDDEN | 403 | 관리자 아님, CSRF 토큰 없음 | ✅ |
| IMAGE_NOT_FOUND | 404 | 이미지가 없음 (남의 이미지도 404) | ✅ |
| JOB_NOT_FOUND | 404 | 검사 요청(`job_id`)이 없음 (남의 요청도 404) | ✅ 12/16 |
| PAGE_NOT_FOUND | 404 | 이미지 목록에 없는 페이지 (`?page=` 0, 글자, 마지막보다 큼) | ✅ 12/10 |
| METHOD_NOT_ALLOWED | 405 | 허용하지 않는 메서드 | ✅ |
| USERNAME_TAKEN | 409 | 아이디 중복 (동시 가입 포함) | ✅ |
| DUPLICATE_REQUEST | 409 | 같은 `request_id`가 또 옴 (중복 클릭) | ✅ |
| ~~DEVICE_NOT_REGISTERED~~ | ~~400~~ | ~~업로드한 PC의 `DEVICE_CODE`가 Device에 없음~~ | 12/10 Device 삭제로 쓰지 않음 |
| AI_BAD_RESPONSE | 502 | AI 서버 오류 응답(AI 서버 500 `INFERENCE_FAILED` 포함), JSON 아님, `model_key`가 DB와 다름, 그 밖의 요청 오류(잘못된 주소 등, 12/14 추가 — 500으로 새지 않게) | ✅ |
| AI_SERVER_DOWN | 503 | AI 서버에 연결 안 됨 | ✅ (12/16부터 API-11 응답. API-04에서는 worker가 받아 Job을 FAILED로 바꾸고 로그에 남김) |
| QUEUE_UNAVAILABLE | 503 | 검사 대기열(Redis)에 넣지 못함 → Job을 FAILED로 바꾸고 접수하지 않음 | ✅ 12/16 |
| AI_TIMEOUT | 504 | AI 서버가 5초 안에 응답 없음 | ✅ (API-04에서는 위와 같이 worker 로그로) |

- 12/16 비동기부터 API-04의 AI 오류(502·503·504)는 화면으로 바로 가지 않는다. worker가 Job을 FAILED로 바꾸고, 화면은 API-14에서 `status: FAILED`와 `INSPECT_FAILED`를 받는다. 실제 원인 코드(`AI_SERVER_DOWN` 등)는 worker 로그 `task_failed`의 `error_code`·`stage`에 남는다 (실패 이유는 DB에 저장하지 않기로 12/16 결정).

- 오류 메시지 언어: ✅ 12/10 `LANGUAGE_CODE='ko-kr'`로 바꿔 입력 검수 오류가 한국어로 나온다 (예: `username: 이 필드는 필수 항목입니다.`).

### API-01. `inspector` — 사용자 페이지

`GET /inspector/` → `kimchi/inspector.html`. 로그인 상태면 U-6 입력창·버튼 대신 U-6-1(아이디·권한·로그아웃)을 보여주고, `is_director = True`면 `admin_btn`도 보여준다.

- ✅ 12/15 첫 주소: `GET /` → 302 `/inspector/` (`kimchi/urls.py` `RedirectView`, 이동윤). 함수가 없는 주소 이동이라 엔드포인트 개수(13개)에는 세지 않는다.

### API-02. `upload_images` — 이미지 업로드 (`folder_open`)

00 흐름: 이미지 업로드 버튼 → 사진 선택 → 업로드·DB 저장 (12/15: 폴더 선택 창은 파일이 안 보여 사진 선택으로 바꿈). 파일을 `drf/media/inspector/YYYY/MM/DD/`에 저장하고 한 장마다 UploadedImage 1줄을 저장한다.

- 확장자는 jpg, jpeg, png, bmp만. **하나라도 아니면 전부 저장하지 않고** 400 `NOT_IMAGE`
- `folder_name` 1~255자, 파일 이름은 200자에서 잘림, 이름이 겹치면 뒤에 문자가 붙음
- ~~장치: PC에 고정된 `DEVICE_CODE`로 Device를 찾아 `device_id`로 저장, 없으면 400 `DEVICE_NOT_REGISTERED`~~ → 12/10 Device 삭제. 장치 없이 저장한다
- ✅ 12/15 서버 중복 확인: **로그인한 사용자가 이미 올린 파일명**(`original_name`)은 폴더와 상관없이 저장하지 않고 건너뛴다. 한 요청 안에 같은 이름이 두 번 와도 한 번만 저장. 새로 저장한 게 있으면 201, **전부 건너뛰면 200** (`count: 0`). 응답에 `skipped`(개수)·`skipped_names`(파일명) 추가 — 기존 키는 그대로 (09 규약 5-4). 테스트 13·14번

요청 (`multipart/form-data`)

```plain text
folder_name: "line1_1204"
images: [kimchi_001.jpg, kimchi_002.jpg, ...]
```

응답 (201 / 전부 건너뛰면 200, 형식은 같음)

```json
{
  "count": 2,
  "skipped": 1,
  "skipped_names": ["kimchi_000.jpg"],
  "images": [
    {"id": 1, "folder_name": "line1_1204", "original_name": "kimchi_001.jpg",
     "file_path": "/media/inspector/2026/12/04/kimchi_001.jpg", "uploaded_at": "2026-12-04T10:15:30+09:00", "decision": null},
    {"id": 2, "folder_name": "line1_1204", "original_name": "kimchi_002.jpg",
     "file_path": "/media/inspector/2026/12/04/kimchi_002.jpg", "uploaded_at": "2026-12-04T10:15:30+09:00", "decision": null}
  ]
}
```

화면 (12/9, 12/14·12/15 수정): 사진 선택(`accept="image/*" multiple`)은 브라우저가 폴더 이름을 알려 주지 않아 `folder_name`은 **`upload`로 고정**한다 (12/15). 보내기 전에 `GET /inspector/images/`로 **내 전체 목록**을 받아 같은 파일명은 빼고 보낸다 (12/15: 폴더와 상관없이 파일명만 비교 — 예전에 다른 폴더 이름으로 올린 사진도 걸러짐). 서버도 한 번 더 확인한다(위). 화면 문구의 건너뛴 장수 = 화면에서 뺀 것 + 서버 `skipped`. 저장 후 목록의 **마지막 페이지**(API-03 `?page=`)를 불러와 마지막 이미지를 `main_img`에 표시한다 (12/14).

- ✅ 12/30 카메라 사진도 이 API로 저장한다. 화면 `camera_btn`이 보내며 `folder_name`은 **`camera`**(업로드 버튼은 `upload`). 파일 이름은 `촬영시각_촬영ID앞8자리.jpg`(예: `20261230_152833_4f01c03b.jpg`)라 같은 이름으로 건너뛰는 일이 없다. 사진은 1920×1920 안으로 줄이고 2MB 이하 JPG로 보낸다(`win_camera.py` `prepare()`).
- 서버 코드는 바꾸지 않았다. 요청·응답 형식은 위와 같다.

### API-03. `image_list` — 이미지 목록 (`img_list`)

`GET /inspector/images/?folder_name=line1_1204&page=1`. **로그인한 사용자 본인이 올린 이미지만** 조회한다 (관리자도 본인 것만). `folder_name`을 빼면 그 사용자의 전체 이미지를 돌려준다.

응답 (200): API-02와 같은 형식. `decision`이 null이면 아직 추론하지 않은 이미지다.

페이지 (✅ 12/10 API 이동윤 `5c2267b`, 12/14 화면 권지현)

- `page`가 **없으면** 지금처럼 전체를 돌려준다 (기존 키 그대로, 09 규약 5-4).
- `page`가 **있으면** 20장씩(`IMAGE_PAGE_SIZE = 20`) 잘라 주고, 키 `page`·`total_pages`만 더한다. `count`는 그 페이지 장수가 아니라 **전체 장수**다.
- 없는 페이지(0, 글자, 마지막보다 큼)는 404 `PAGE_NOT_FOUND` "없는 페이지입니다". 이미지가 0장이면 `page=1`은 200 `{"count": 0, "page": 1, "total_pages": 1, "images": []}`.

```json
{"count": 45, "page": 3, "total_pages": 3, "images": [ ... 5장 ... ]}
```

화면 U-5 (12/14): 제목 옆 `img_count`에 `count`(예: 45장), 목록 아래 `page_prev` · `page_info`(`3 / 3`) · `page_next`. 첫 페이지에서 이전, 마지막 페이지에서 다음 버튼을 막는다. 고른 이미지가 보이는 페이지에 있으면 선택 표시를 유지한다.

### API-04. `inspect` — 검사 접수 (`ai_btn`)

12/16 10회차부터 **접수와 처리를 나눈다.** Django는 접수만 하고 202로 바로 응답하고, 실제 추론·판정·저장은 Celery worker(`kimchi/tasks.py` `run_inspection`)가 한다. 화면은 받은 `job_id`로 API-14를 1초마다 조회한다.

처리 순서 (00 F-003 흐름)

1. 화면: `ai_btn`을 비활성화한다 (중복 클릭 방지, REQ-INS-02)
2. 입력 검수 → 이미지가 없거나 남의 이미지면 404 `IMAGE_NOT_FOUND`
3. **이미 성공한 추론이 있는 이미지면 저장된 결과를 200으로 돌려주고 끝낸다** (재검사 정책 [미정]). 조회는 `UploadedImage.latest_success_event()` (12/10 S-3). Job을 만들지 않는다. 로그 `inspect_cached`
4. InspectionJob을 **PENDING**으로 저장. `request_id`는 화면이 보내면 그 값, 없으면 서버가 만든다. **같은 `request_id`가 또 오면 409 `DUPLICATE_REQUEST`**
5. 대기열(Redis)에 `job_id`만 넣는다. **넣지 못하면 Job을 FAILED로 바꾸고 503 `QUEUE_UNAVAILABLE`** (PENDING으로 남기지 않음). 로그 `enqueue_failed`
6. **202 `{job_id, status: "PENDING"}`로 바로 응답**. 로그 `inspect_accepted`
7. (worker) Job을 PENDING → **RUNNING**으로 바꾼다 (이미 다른 worker가 가져갔으면 건너뜀). 로그 `task_start`(`queue_wait_ms`)
8. (worker) 이미지를 읽어 FastAPI `/predict` 호출 (대기 5초, `X-Job-Id` 헤더로 같은 `job_id` 전달). 로그 `ai_done`
9. (worker) 검출마다 `is_valid = confidence ≥ threshold`로 판정 — 기준 통과 검출이 있으면 **NG**, 검출이 없으면 **OK**, 검출은 있지만 모두 기준 미만이면 **UNKNOWN**
10. (worker) InferenceEvent 1줄 + DetectionResult N줄 저장, Job을 **SUCCESS**로 바꾸고 `durations_ms` 저장 (`queue_wait`, `ai_http`, `inference`, `save`, `total`). 로그 `task_success`
11. (worker) 실패하면 Job을 **FAILED**로 바꾼다 (OK/NG로 저장하지 않음). 로그 `task_failed`(`error_code`, `stage` = image·ai·save). **자동 재시도는 하지 않는다** (12/16 결정)
12. 10분이 지나도 끝나지 않은 PENDING·RUNNING은 서버를 켤 때 FAILED로 정리한다 (`InspectionJob.fail_stale()`, `INSPECT_STALE_MINUTES=10`)

판정 기준: ✅ 클래스별 — 병해·갈변(class 5) 0.20, 나머지 0.50 (12/9 합의, `.env`로 변경, 0절). 판정 코드는 TODO_20261209 8번(이동윤). InferenceEvent `threshold`는 한 값만 저장한다(기본 기준 `0.5`). [확인 필요] 클래스별 기준을 어디에 남길지 (threshold 컬럼은 한 값)

요청

```json
{"image_id": 1, "request_id": "req-1733300130-ab12"}
```

응답 (202: 접수, 12/16)

```json
{"job_id": "6f1c2d3e-…", "status": "PENDING"}
```

응답 (200: 저장된 결과. API-14의 SUCCESS 본문도 같은 형식에 `"status": "SUCCESS"`가 붙는다)

```json
{
  "already_inspected": false,
  "event_id": "evt-20261204-0001",
  "decision": "NG",
  "threshold": 0.5,
  "recorded_at": "2026-12-04T10:15:31+09:00",
  "detections": [
    {"class_id": 0, "label": "나뭇잎·종이류", "confidence": 0.92, "box": [120, 340, 260, 410], "is_valid": true},
    {"class_id": 5, "label": "병해·갈변", "confidence": 0.15, "box": [800, 200, 860, 250], "is_valid": false}
  ],
  "class_list": [
    {"class_id": 0, "label": "나뭇잎·종이류", "count": 1}
  ],
  "class_all": {"total": 1, "below_threshold": 1, "message": "이물 1개가 검출되었습니다 (기준 미달 1개)"}
}
```

| 응답 키 | 화면 요소 |
| --- | --- |
| `detections` | `ai_img`: 원본 이미지 위에 박스와 클래스 이름 그리기 (`box` = `[x1, y1, x2, y2]` 원본 픽셀 정수 좌표. 원본 크기는 JS가 `naturalWidth`·`naturalHeight`로 읽음) |
| `class_list` | `class_list`: 클래스별 개수 (`is_valid = true`만 셈). 12/15 화면은 그 아래에 기준 미달 검출을 회색 "기준 미달 n개" 줄로 클래스별로 더 보여준다 (`detections`의 `is_valid = false`로 셈) |
| `class_all` | `class_all`: 종합 (12/15 `below_threshold` 추가). `total` = 기준 통과 개수, `below_threshold` = 기준 미달 개수(0.10 이상 ~ 기준 미만). 문구 — NG: "이물 n개가 검출되었습니다" (+ 기준 미달이 있으면 " (기준 미달 m개)") / UNKNOWN: "기준 미달 검출 m개 — 확인이 필요합니다" / OK: "이물이 없습니다" (예전에는 UNKNOWN도 "이물이 없습니다"였음, 최종점검리뷰 C-7) |
| `decision` | `result_text`: 판정 결과 OK · NG · UNKNOWN |

이물이 없으면(`detections`가 빈 배열) `ai_img`에 원본 이미지를 그대로 보여주고 "이물이 없습니다"를 표시한다.

⚠ 주의

- ~~실제 YOLO를 CPU로 1920 추론하면 5초를 넘을 수 있다 → 504 [확인 필요 — PC2 실측]~~ → 해소: API 전체 CPU 207ms (12/9, 체크리스트 #13)
- AI 서버는 한 번에 1장만 처리한다(lock). 12/16부터 worker 2개(`CELERY_WORKER_CONCURRENCY=2`)가 동시에 보내도 AI 앞에서 차례를 기다린다. 12/17 측정: 10건이 몰릴 때 AI 앞 대기(`lock_wait_ms`) 평균 82ms, 큐 대기는 뒤 건일수록 늘어 최대 약 1초 (06 1-7)
- AI 서버의 400(`NOT_IMAGE` 등)·500(`INFERENCE_FAILED`, 12/14)이 Django에서 502 `AI_BAD_RESPONSE`로 바뀐다. ✅ 12/14 A-2(김주한 f1be852): 메시지에 원래 상태 코드와 code가 같이 붙는다 — 예: "AI 서버 오류 응답 (HTTP 500 INFERENCE_FAILED)". 응답 `code`는 502 `AI_BAD_RESPONSE` 그대로
- ⚠ 더미 모드 결과도 `kimchi_yolo_v4_1s` 이름으로 DB에 저장돼 통계에 섞인다. Django가 `mode`를 확인하지 않음 [미정]. 12/14부터 AI 서버 응답에 `mode`(`yolo`/`dummy`)가 있으니 **시연·점검 전에 `/health`가 `"mode": "yolo"`인지 먼저 확인**한다. 12/14 재현(김주한): `KIMCHI_MODEL_PATH` 없이 켜고 검사 → 201 NG, 검출 3개가 `kimchi_yolo_v4_1s`로 저장. 이때 관리자 통계 `ops.ai_server`도 `"ok"`로 보인다 (`_ai_server_status()`가 `mode`를 보지 않음)

실패 응답 (503, 12/16 — 대기열에 넣지 못함)

```json
{"error": {"code": "QUEUE_UNAVAILABLE", "message": "검사 대기열에 연결할 수 없습니다"}}
```

- 12/17 확인(김도은): Redis를 끈 상태에서 503은 나오지만 응답까지 **약 7.8초** 걸린다 (Celery가 브로커 연결을 다시 시도하는 시간). [확인 필요] 바로 알리도록 연결 대기 시간을 줄일지
- 캡처 `img/04_Network_inspect201.png`는 12/15 동기(201) 응답이다. 비동기 202·API-14 응답 캡처로 바꿀 예정

| 🟨 <mark>![F12 Network: POST /inspector/inspect/ 응답 — class_all.below_threshold](img/04_Network_inspect201.png)</mark> |
| --- |
`already_inspected: false` = 새로 검사한 응답(201). 기준 미달 검출이 없어 `below_threshold`는 0.
| --- |
| 🟨 파일: `img/04_Network_inspect201.png`<br>보여줄 것: F12 Network: `POST /inspector/inspect/` 201 응답(`class_all.below_threshold` 보이게)<br>가리기: 요청 헤더의 쿠키·`X-CSRFToken` 값, 김치 사진 |
| --- |

### API-14. `inspect_status` — 검사 상태 조회 (12/16)

`GET /inspector/inspect/<job_id>/` — 화면(`waitForResult()`)이 1초마다 부른다. 본인 요청만 볼 수 있다 (남의 `job_id`는 404).

| Job 상태 | 응답 (모두 200) |
| --- | --- |
| PENDING (대기열에서 기다리는 중) | `{"job_id": "…", "status": "PENDING"}` |
| RUNNING (worker가 검사하는 중) | `{"job_id": "…", "status": "RUNNING"}` |
| SUCCESS | API-04의 200 결과 본문 + `"status": "SUCCESS"` (`already_inspected: false`) |
| SUCCESS인데 결과가 없음 | `{"job_id", "status": "FAILED", "error": {"code": "RESULT_MISSING", …}}` (정상이면 생기지 않음, Mart V6 검증 항목) |
| FAILED | `{"job_id", "status": "FAILED", "error": {"code": "INSPECT_FAILED", "message": "검사에 실패했습니다. 잠시 후 다시 시도해 주세요"}}` |

- 실패 이유는 DB에 저장하지 않는다. 원인은 worker 로그 `task_failed`의 `error_code`로 찾는다 (같은 `job_id`, 07 로그 규약).
- 화면은 60번(약 60초) 조회해도 끝나지 않으면 "결과 다시 확인" 버튼(`recheck_btn`)을 보여 준다. 401·403·404는 바로 멈추고, 연결 오류는 3번 연속이면 멈춘다 (6-2).
- [확인 필요] SUCCESS 응답에 `durations_ms`가 없다. 넣으면 실험 스크립트(`scripts/load_test.py`)가 건별 7구간을 바로 기록할 수 있다.

### API-16. `recent_jobs` — Pi 최근 검사 결과 (12/30)

Pi 신호등(16-02)이 약 1초마다 읽는다. 교안 신호등 프로그램은 **최신순 배열이고 `id`·`status`·`decision`이 있으면 코드를 고치지 않고 쓴다**(16-02 STEP 6). 이동윤이 이 형식으로 구현했다 (12/30 `434d94b`, 테스트 `RecentJobsTest`).

| 항목 | 값 | 비고 |
| --- | --- | --- |
| 주소 | `GET /api/jobs/` | 교안 기본 주소와 같아 Pi `JOBS_URL`을 바꾸지 않는다 |
| 인증 | `Authorization: Bearer <PI_READ_TOKEN>` | 서버에 토큰이 없으면 모두 401 `INVALID_PI_TOKEN`. 이 토큰으로 다른 API는 못 쓴다. POST는 405. 토큰은 `.env`·K8s Secret에만 |
| 개수 | 최근 10건, DB 조회 1번 | Pi는 첫 번째 한 건만 쓴다 |
| `id` | `InspectionJob.id` (UUID 문자열) | 화면·Worker·Jetson·DB와 같은 검사 ID |
| `status` | `PENDING` · `RUNNING` · `SUCCESS` · `FAILED` | DB 값 그대로. 교안 신호등은 `FAILURE`를 쓰므로 Pi 쪽 `result_rules.py`가 `FAILED`도 받게 고쳤다 (권지현 12/30) |
| `decision` | `OK` · `NG` · `UNKNOWN`, 검사 중·실패는 `null` | `InferenceEvent.decision`. 실패를 NG로 보이지 않게 |
| DB 변경 | 없음 | 기존 표를 읽기만 한다 |

응답 예 (200)

```json
[
  {"id": "13c6f960-f4a2-4170-a484-c29f73ff36a3", "status": "SUCCESS", "decision": "NG"},
  {"id": "8f2e...", "status": "SUCCESS", "decision": "OK"}
]
```

Pi 신호등 표시

| 응답 | 신호등 |
| --- | --- |
| `PENDING`·`RUNNING` | 검사 중 (둘 다 꺼짐) |
| `SUCCESS` + `OK` | 초록 "OK · 정상" |
| `SUCCESS` + `NG` | 빨강 "NG · 이물" |
| `SUCCESS` + `UNKNOWN` | 판정 보류 (둘 다 꺼짐) |
| `FAILURE` | 오류 (둘 다 꺼짐) |
| 응답 없음·형식 다름 | 오류 "Django 조회 실패" |

### API-05. `signup` — 회원가입 (`reg_account`)

화면: 아이디·비밀번호 입력 → 회원가입 버튼. 서버: 아이디 중복 확인 → 비밀번호를 암호화해 저장. 가입하면 항상 작업자(`is_director = False`)다.

권한 부여는 API를 만들지 않는다. 관리자가 DB(또는 `/admin/`)에서 `is_director`를 True로 바꾸면, 새로고침부터 관리자 페이지 버튼이 보이고 `/dashboard/`에 들어갈 수 있다.

요청

```json
{"username": "worker01", "password": "<비밀번호>"}
```

응답 (201)

```json
{"username": "worker01", "is_director": false}
```

- `username` 최대 150자. 중복이면 409 `USERNAME_TAKEN` (거의 동시에 가입한 경우도 409)
- ⚠ 비밀번호 규칙(최소 8자 등)이 settings에 있지만 적용되지 않음 [미정]

### API-06. `login_view` · API-07. `logout_view` — 세션 로그인 · 로그아웃 (화면용)

JS가 `fetch`로 부르고 JSON을 받는다. 안에서는 Django 기본 함수 `authenticate()`, `login()`, `logout()`을 쓴다.

| 항목 | 로그인 | 로그아웃 |
| --- | --- | --- |
| 요청 | `{"username": "worker01", "password": "<비밀번호>"}` | 본문 없음 |
| 성공 | 200 `{"username": "worker01", "is_director": false}` | 200 `{"message": "로그아웃되었습니다"}` |
| 실패 | 400 `INVALID_INPUT`, 401 `LOGIN_FAILED` | 401 `LOGIN_REQUIRED` |
| 화면 | U-6 입력창·버튼을 숨기고 U-6-1에 `worker01 (작업자)` 표시. `is_director`가 true면 `admin_btn` 표시 | U-6 입력창·버튼을 다시 보여 줌 (관리자 페이지에서는 `/inspector/`로 이동) |

- 로그아웃 버튼은 U-6-1(사용자 페이지)과 A-8(관리자 페이지) 두 곳에 있고 같은 API-07을 부른다.
- 로그아웃하면 장비는 촬영과 컨베이어를 즉시 멈춘다 (장비 쪽 처리, 재개 방법 [보류]).
- JWT로 부르면 세션이 없어 지울 것이 없다. 토큰은 앱이 지운다. 이 안내를 응답에 넣는 코드(V-4)는 12/14 **[보류]**로 주석 처리 (장치 미사용, 다시 쓸 때 주석 해제). 세션 로그아웃 테스트는 12/14 추가.

### API-08. `dashboard` — 관리자 페이지

`GET /dashboard/` → `kimchi/dashboard.html`. 숫자는 페이지가 열린 뒤 JS가 API-09를 불러서 채운다. 서버가 세션으로 확인한다: 로그인 안 했으면 `/inspector/`로 이동, `is_director = False`면 403 `FORBIDDEN`.

### API-09. `dashboard_stats` — 관리자 통계

`GET /dashboard/stats/?start=2026-11-28&end=2026-12-04`

- 기간을 안 주면 **오늘 포함 최근 7일**, 최대 366일, 형식 `YYYY-MM-DD`. start가 end보다 늦으면 400
- (12/31 16-4) 기간이 Gold와 같고(오늘까지 30일) 최신 `MartSnapshot` 검증이 통과면 **Gold 파일**(`daily_inspection_summary.json`·`daily_defect_summary.json`)을 읽는다. 응답에 `"source": "gold"`, `"gold": {"snapshot_id", "generated_at", "source_count"}`. 아니면 아래처럼 운영 DB (`"source": "db"`, `"gold": null`). `?source=db`로 운영 DB를 강제할 수 있다
- **운영 DB에서 요청할 때마다 바로 집계**한다 (`kimchi/mart.py` `inspection_summary`·`defect_summary`). Mart 파일은 12/10부터 **Silver**를 읽어 만들고, 두 숫자가 같은지는 Mart 검증 **V8·V9**가 확인한다 → 화면 숫자 = Mart 숫자 (05 5-4, 07 7-2)
- 오늘 현황(A-4)은 오늘 날짜 행이다. 오늘이 기간 안이면 `daily`에서 꺼내 쓴다 (12/10, 같은 날을 두 번 집계하지 않음). 데이터가 없는 날은 0으로 채운다

응답 (200)

```json
{
  "today": {
    "date": "2026-12-04", "total_count": 120, "ok_count": 100, "ng_count": 15, "unknown_count": 5,
    "avg_inference_ms": 47.5
  },
  "daily": [
    {"date": "2026-12-03", "ok_count": 90, "ng_count": 12, "unknown_count": 3, "total_count": 105, "avg_inference_ms": 49.1},
    {"date": "2026-12-04", "ok_count": 100, "ng_count": 15, "unknown_count": 5, "total_count": 120, "avg_inference_ms": 47.5}
  ],
  "defects": [
    {"date": "2026-12-04", "class_id": 0, "label": "나뭇잎·종이류", "detect_count": 9},
    {"date": "2026-12-04", "class_id": 1, "label": "플라스틱·돌·금속류", "detect_count": 6}
  ],
  "ops": {
    "models": [
      {"model_key": "kimchi_yolo_v1", "version": "1.0", "status": "INACTIVE"},
      {"model_key": "kimchi_yolo_v4_1s", "version": "v4_1s", "status": "ACTIVE"}
    ],
    "ai_server": "ok"
  }
}
```

| 응답 키 | 데이터 | 화면 |
| --- | --- | --- |
| `today` | `daily_inspection_summary` 오늘 행 | A-4 |
| `daily` | `daily_inspection_summary` 기간 행 | A-5 |
| `defects` | `daily_defect_summary` 기간 행 (`is_valid = True`만) | A-6 |
| `ops` | AIModel, FastAPI `/health` (`devices`는 12/10 삭제) | A-7 |

- 키 이름은 05 문서 5-5 Mart 컬럼명과 같다.
- 불량 판정률은 화면에서 `ng_count ÷ (ok_count + ng_count)`로 계산한다. 분모가 0이면 N/A.
- ~~`devices`~~: 12/10 Device 삭제로 `ops`에서 뺐다 (코드에 주석으로 남김).
- 화면(12/9)은 `?start=`(30일 전)`&end=`(오늘)로 30일을 요청하고, `daily`에서 `total_count > 0`인 날의 마지막 7일만 A-5에 그린다. A-6은 `defects`에서 같은 7일만 날짜별·클래스별로 쌓는다. 서버 변경 없음.
- 기록이 없으면 화면은 흐린 예시 막대와 안내 문구를 그린다 (가짜 숫자 없음).
- 화면 처리 (12/10, `dashboard.js` `loadStats()`): 연결 실패 / 401 → `/inspector/` 이동 / 403·400·500 → 서버 `error.message` / 그리기 오류를 나눠 `stats_msg`에 안내하고, 실패해도 이전 숫자·그래프는 지우지 않는다. A-4는 분모 0이면 N/A, `avg_inference_ms`가 `null`이면 `-`. A-7은 `ops`를 **AI 서버 / 모델 두 묶음**으로 표시 (장치 묶음은 12/10 삭제).

### API-10. `health` · API-11. `predict` — ai_gateway (✅ 구현됨)

DB에 저장하지 않는다. **로그인한 사람만** 부를 수 있다 (12/7 결정, ✅ 코드 반영).

| 확인 | 기대 결과 |
| --- | --- |
| 로그인 안 하고 health | 401 `LOGIN_REQUIRED` |
| `GET /api/ai/health/` | 200 `{"status":"ok","model_key":"kimchi_yolo_v4_1s","mode":"yolo","device":"GPU"}` (`KIMCHI_MODEL_PATH`가 없으면 `"mode":"dummy"`, 12/14) |
| `POST /api/ai/predict/` + form-data `file` | 200, `detections` |
| predict, 파일 없음 | 400 `FILE_REQUIRED` |
| AI 서버를 끄고 health | 503 `AI_SERVER_DOWN` |
| predict, 이미지가 아닌 파일 | 502 `AI_BAD_RESPONSE` "AI 서버 오류 응답 (HTTP 400 NOT_IMAGE)" (12/14 A-2) |
| AI 서버가 2초 안에 health 응답 없음 | 504 `AI_TIMEOUT` "AI 서버가 2초 안에 응답하지 않았습니다" (12/14 A-1) |

### API-12. `token` · API-13. `token_refresh` — JWT (API·장치용, ✅ 12/8 구현)

| 항목 | 발급 (API-12) | 재발급 (API-13) |
| --- | --- | --- |
| 요청 | `{"username": "worker01", "password": "<비밀번호>"}` | `{"refresh": "<refresh>"}` |
| 성공 | 200 `{"access": "...", "refresh": "...", "username": "worker01", "is_director": false}` | 200 `{"access": "...", "refresh": "..."}` (refresh도 새로 줌) |
| 실패 | 400 `INVALID_INPUT`, 401 `LOGIN_FAILED` | 401 `LOGIN_REQUIRED` (refresh 만료·변조) |

- 이후 요청 헤더: `Authorization: Bearer <access>`. access 5분, refresh 10분
- `is_director`는 응답 본문에만 있고 토큰 claim에는 없다
- 로그아웃은 클라이언트가 토큰을 지우기만 한다 (V-4 안내 응답은 12/14 [보류])
- ⚠ 재발급에 쓴 예전 refresh도 만료(10분) 전까지는 다시 쓸 수 있다 (blacklist를 쓰지 않기로 해서, 0절 JWT 로그아웃). 12/15 API 대조에서 200 확인 — 설계대로

---

| 🟨 <mark>![JWT 발급 200 (토큰 값 가림)](img/04_JWT_token.png)</mark> |
| --- |
| 🟨 파일: `img/04_JWT_token.png`<br>보여줄 것: JWT 발급·토큰으로 API 호출 결과 (PC1 12/8 캡처 중 1장)<br>가리기: access·refresh 토큰 값 전부 |

## 6. 화면 → JS → API 연결

### 6-1. 규칙

- HTML의 input·button은 **모두 id를 붙이고, JS에서 그 id로 찾아 함수를 연결**한다.
- `onclick="..."`은 쓰지 않는다. `<form>` 제출을 쓸지는 화면 담당이 정한다 (6회차 수업자료는 로그인·회원가입에 form 허용).
- `<button>`에는 **항상 `type="button"`**을 적는다. type을 빼면 기본값이 submit이라, 버튼이 여러 개일 때 어느 버튼을 눌러도 제출되고 Enter는 첫 번째 버튼으로 처리된다.
- 파일 선택 input은 버튼 없이 `change` 이벤트로 함수를 부른다 (`folder_open`, 12/15부터 사진 선택 `accept="image/*" multiple`).
- 화면은 **세션 방식**이다. CSRF 토큰은 페이지에 `{% csrf_token %}`을 한 번 두고, JS가 읽어 헤더 `X-CSRFToken`에 넣는다. (JWT `Authorization` 헤더는 API·장치용)
- `ai_btn`을 누를 때마다 `request_id`를 새로 만들어 보낸다 (중복 클릭이면 409).

```js
// 12/9 실제 코드(inspector.js)와 같은 모양으로 줄인 예시
const csrftoken = document.querySelector("[name=csrfmiddlewaretoken]").value;
const aiBtn = document.getElementById("ai_btn");
aiBtn.addEventListener("click", runInspect);

async function runInspect() {
  aiBtn.disabled = true;                       // 중복 클릭 방지
  try {
    const res = await fetch("/inspector/inspect/", {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-CSRFToken": csrftoken},
      body: JSON.stringify({image_id: selectedImageId, request_id: crypto.randomUUID()}),
    });
    const data = await res.json();
    if (!res.ok) { showError(data.error); return; }   // 서버 오류를 NG와 구분
    // data.detections → ai_img, data.class_list → class_list, data.class_all → class_all
  } finally {
    aiBtn.disabled = false;                    // 완료·실패 후 복구
  }
}
```

### 6-2. 사용자 페이지 SCR-001 (`inspector.html` · `inspector.js`)

12/9 코드(`feature/screen` 9cc224f) 기준으로 확정한 이름이다. 12/10 `feature/drf-setup` df0ea9b(PR #5 병합 뒤)에서도 같다. 12/14 U-5 페이지 이동 id 4개(`img_count`, `page_prev`, `page_info`, `page_next`)를, 12/15 검색·이전·다음 id 3개(`img_search`, `img_prev`, `img_next`)를 더했다.

| id | 태그 | 이벤트 | JS 함수 | 부르는 API |
| --- | --- | --- | --- | --- |
| `folder_open` | `<input type="file" accept="image/*" multiple>` (12/15, 예전 `webkitdirectory`) | change | `uploadImages()` (`folder_name` = `upload` 고정, 같은 파일명 빼기 — 12/15 내 전체 목록과 비교) → `loadImageList("last")` (12/14) | API-03(전체) → API-02 → API-03(`?page=`) |
| --- | --- | --- | --- | --- |
| `camera_btn` (12/30) | `<button type="button">` | click | `shootAndInspect()` — 촬영 → 업로드(`folder_name` `camera`) → `loadImageList("last")` → 방금 올린 사진 선택 → `runInspect()` | CAM-02 → API-02 → API-03 `?page=` → API-04 → API-14 |
| `camera_msg` (12/30) | `<p role="status">` | — | 단계 문구: 촬영하는 중 → 업로드하는 중 → 촬영 사진 이름. 오류: 촬영 서버 꺼짐·촬영 실패·업로드 오류 | 없음 |
| `main_img`, `img_name` | `<img>`, `<p>` | — | `selectImage()` 안에서 표시 | 없음 |
| `img_list` | `<ul>` | 페이지 열 때(로그인 상태) / 항목 click | `loadImageList(page)` (12/14 `?page=`, 없는 페이지면 1쪽) / `selectImage()` → 검사한 이미지면 `loadSavedResult()` | API-03 / 없음 · API-04(200) |
| `img_count` (12/14) | `<span>` | — | `loadImageList()` 안에서 `count`장 표시 | 없음 |
| `page_prev`, `page_next` (12/14) | `<button type="button">` | click | `loadImageList(currentPage ± 1)` (첫·마지막 페이지에서 막힘) | API-03 `?page=` |
| `page_info` (12/14) | `<span>` | — | `loadImageList()` 안에서 `page / total_pages` 표시 | 없음 |
| `img_search` (12/15) | `<input type="search">` | input (0.3초 기다림) | `runSearch()` → `showSearchPage()` (파일명에 글자가 들어 있으면, 20장씩 나눠 표시, "검색 n장") | API-03 (전체, 화면에서 거름 — 200장 넘으면 서버 `?q=` 검토) |
| `img_prev`, `img_next` (12/15) | `<button type="button">` ◀ ▶ | click | `moveImage(∓1)` (페이지 끝이면 앞·뒤 페이지로 넘어감, 맨 처음·맨 끝에서 막힘) | API-03 `?page=` (페이지를 넘을 때만) |
| `ai_btn` | `<button type="button">` | click | `runInspect()` → 202면 `waitForResult()`(1초마다, 최대 60번) → `showResult()` / 200이면 바로 `showResult()` (12/16 비동기. 12/15: 누른 순간의 이미지로 결과를 저장·표시) | API-04 → API-14 |
| `job_state` (12/16) | `<p class="badge">` | — | `showJobState()` — PENDING "검사 순서를 기다리는 중"(대기열 n초째) / RUNNING "이물검사 진행 중…"(처리 중 n초째), 끝나면 걸린 시간 | 없음 |
| `recheck_btn` (12/16) | `<button type="button">` | click | `recheckResult()` — 60초를 넘겨 멈춘 검사를 다시 조회 | API-14 |
| (업로드 확인, 12/16) | — | — | `uploadImages()`에서 새 사진이 100장(`UPLOAD_MAX_FILES`)을 넘으면 "한 번에 100장까지 올릴 수 있어요" 안내 (Django 기본 제한 `DATA_UPLOAD_MAX_NUMBER_FILES` = 100) | 없음 |
| `ai_img` | `<canvas>` | — | `drawBoxes(detections)` | 없음 |
| `class_list` | `<ul>` | — | `showClassList(items, detections)` (12/15 기준 미달 회색 줄 `li.below`) | 없음 |
| `class_all` | `<p>` | — | `showResult()` 안에서 서버 `class_all.message` 그대로 표시 (12/15) | 없음 |
| `result_text` | `<p>` | — | `showDecision(decision)` | 없음 |
| `user_id` | `<input type="text">` | — | `readAuthInput()` | — (값은 JSON `username`으로 보냄) |
| `user_pw` | `<input type="password">` | Enter | `readAuthInput()` / `login()` | — (값은 JSON `password`로 보냄) |
| `pw_toggle_btn` | `<button type="button">` | click | `togglePassword()` | 없음 |
| `reg_account` | `<button type="button">` | click | `signup()` | API-05 |
| `login` | `<button type="button">` | click | `login()` → 성공하면 새로고침 | API-06 |
| `user_info` | `<span>` | — | 서버가 페이지에 넣음 (템플릿 `username`, `is_director`) | 없음 |
| `logout` | `<button type="button">` | click | `logout()` → 새로고침 | API-07 |
| `admin_btn` | `<button type="button">` | click | `goDashboard()` | API-08 (페이지 이동) |

### 6-3. 관리자 페이지 SCR-002 (`dashboard.html` · `dashboard.js`)

| id | 태그 | 이벤트 | JS 함수 | 부르는 API |
| --- | --- | --- | --- | --- |
| ~~`date_btn`~~ | — | — | ~~`showDateView()`~~ | 12/9 삭제 |
| ~~`defect_btn`~~ | — | — | ~~`showDefectView()`~~ | 12/9 삭제 |
| `user_btn` | `<button type="button">` | click | `goInspector()` | API-01 (페이지 이동) |
| `logout` | `<button type="button">` | click | `logout()` → `/inspector/` (401도 성공으로 봄, 그 밖의 실패는 버튼에 "로그아웃 실패, 다시 누르기") | API-07 |
| `today_title`, `today_summary` | `<h2>`, `<div>` | 페이지 열 때 | `loadStats()` → `drawAll()` → `showTodaySummary()` | API-09 |
| `ops_status` | `<div>` | 페이지 열 때 | `showOpsStatus()` → `addGroup()`(AI 서버·모델 두 묶음, 장치는 12/10 삭제) → `addStatusRow()`. 12/15 모델은 **ACTIVE만** 표시 (예전 v1 INACTIVE 숨김) | API-09 |
| `daily_chart`, `daily_empty`, `daily_tip` (12/15) | `<canvas>`, `<p>`, `<div>` | 페이지 열 때, 창 크기 바뀔 때 / 막대 위 mousemove·mouseleave | `showDailyChart()` → `drawBars()` / `showTip()` "12-15 · 불량 27건" | API-09 |
| `defect_chart`, `defect_empty`, `defect_tip` (12/15) | `<canvas>`, `<p>`, `<div>` | 페이지 열 때, 창 크기 바뀔 때 / 막대 위 mousemove·mouseleave | `showDefectChart()` → `drawBars()` / `showTip()` "12-15 · 1 플라스틱·돌·금속류 42개" | API-09 |
| `stats_msg` | `<p>` | 오류일 때 (연결·서버 문구·그리기 오류 구분, 성공하면 지움) | `loadStats()` | — |

id는 00·01 문서의 이름을 그대로 쓴다. 12/9 코드 기준으로 (제안)을 뗐다.

---

## 7. FastAPI 상세 (ai_service)

- 12/30부터 운영 AI 서버는 Jetson(`<JETSON_IP>:8001`, 컨테이너 `team-edge-ai`, 이미지 `team-edge-ai:onnx`)이다. 모델은 `kimchi_yolo_v4_1s.onnx`(11MB)를 ONNX Runtime CPU로 읽는다. AI-01·AI-02의 요청·응답 형식은 바뀌지 않았다(`/health`의 `device`는 `CPU`).

| 항목 | 값 |
| --- | --- |
| 실행 | `KIMCHI_MODEL_PATH=…/kimchi_yolo_v4_1s.pt uvicorn main:app --port 8001` (127.0.0.1), 문서 `http://127.0.0.1:8001/docs`. 코드 `feature/drf-setup` 21eaf4d (12/14) |
| 가중치 | ✅ 12/9 **`kimchi_yolo_v4_1s.pt`** (`handoff_v4_1s.zip`, 김도은 → 김주한, Git 없음, 타일 안 씀). 예전 `final_best.pt`에서 교체. 12/14부터 경로는 **환경변수 `KIMCHI_MODEL_PATH`로만** 받는다 (코드 안 기본 경로 없음, F-1). 없으면 **더미 모드** |
| 추론 설정 | 입력 해상도 `IMGSZ = 1920` (학습·평가와 같음), **`CONF_MIN = 0.10` 미만 검출만 버림** (판정 기준 0.50·병해 0.20은 Django가 적용 — 병해 0.20도 이 범위 안이라 ai_service 수정 불필요). 같은 클래스 포함 박스 정리: 작은 박스가 큰 박스 안에 80% 이상(`CONTAIN_RATIO`) 들어가면 신뢰도 높은 박스만 남김 (12/15 B안 `remove_contained`, 김도은 8755944, 판정 결과는 같음, 검출 개수는 줄 수 있음. 다른 클래스끼리는 [보류]) |
| 동시 처리 | 한 번에 1장 (lock). GPU가 있으면 자동 사용. 12/16 Docker 이미지는 **CPU판 PyTorch**이고 compose에 GPU 설정이 없어 항상 CPU로 돈다 (`/health` `"device":"CPU"`, 선정 이유는 06 1-7) |
| 로그 (12/16~17) | `시각(+09:00) 레벨 fastapi 이벤트 key=value` 한 줄. `model_ready`, `predict_received`, `predict_start`(`lock_wait_ms`), `predict_end`(`inference_ms`, `duration_ms`), `predict_error` 등. 요청 헤더 `X-Job-Id`를 읽어 `job_id`로 찍는다 (김주한 1a84973, 시각 0b00cf3) |
| Django 대기 시간 | ✅ `/predict` 5초 (`TIMEOUT_SEC`), `/health` 2초 (`HEALTH_TIMEOUT_SEC`, 12/14 A-1 `f1be852`) — health를 기다리느라 관리자 통계가 5초씩 멈추지 않게 |
| 모델 키 | ✅ 12/9 **`MODEL_KEY = "kimchi_yolo_v4_1s"`** (예전 `kimchi_yolo_v1`) — DB AIModel에 같은 `model_key`가 반드시 있어야 함 (migration 0009). 없으면 Django가 502 `AI_BAD_RESPONSE`. 12/14 응답 예시도 `kimchi_yolo_v4_1s`로 바꿈 |
| 응답 `mode` | ✅ 12/14 (F-2) — `/health`·`/predict` 응답에 `"mode": "yolo"`(실제 추론) / `"dummy"`(더미) |
| 설치 | torch 2.14.1, ultralytics 8.4.175, opencv (용량 큼) |

### AI-01. `/predict`

요청: `multipart/form-data`, `file` = 이미지 1장. 헤더 `X-Job-Id`(선택, 12/17) = InspectionJob `id` — worker가 보내고, AI 서버 로그를 같은 `job_id`로 잇는 데만 쓴다 (권지현 9e92e69, 김주한 패치)

응답 (200)

```json
{
  "status": "ok",
  "model_key": "kimchi_yolo_v4_1s",
  "mode": "yolo",
  "image_size": {"width": 4848, "height": 2704},
  "detections": [
    {"class_id": 0, "label": "나뭇잎·종이류", "confidence": 0.92, "box": [120, 340, 260, 410]}
  ],
  "inference_ms": 48.2
}
```

- FastAPI는 **검출만** 돌려준다. `is_valid`, `decision` 판정과 DB 저장은 Django가 한다.
- `label`은 모델 `names` 그대로 (02 클래스표 0~6, 최대 50자). `box`는 원본 px 정수 `[x1, y1, x2, y2]`.
- `image_size`는 원본 이미지 크기다 (실제 촬영 원본 4848 × 2704). 모델 입력 크기 `IMGSZ 1920`과는 다르다. DB에 저장하지 않는다 (02 2-2).
- `inference_ms`는 모델 추론 시간만이다. Django가 InspectionJob `durations_ms.inference`에 저장한다 (KPI-06 평균 추론 시간).
- 검출이 없으면 `detections`는 빈 목록(정상 응답).
- 오류 (12/8 김주한 대조, `18_FastAPI_test_report`):

| 상황 | FastAPI 응답 | Django가 받았을 때 |
| --- | --- | --- |
| 빈 파일 (0 byte) | 400 `FILE_REQUIRED` | 502 `AI_BAD_RESPONSE` "(HTTP 400 FILE_REQUIRED)" |
| 이미지로 읽을 수 없음 | 400 `NOT_IMAGE` | 502 `AI_BAD_RESPONSE` "(HTTP 400 NOT_IMAGE)" |
| `file` 필드 자체가 없음 | 422 (FastAPI 기본 형식 `{"detail":[…]}`) | 502 "(HTTP 422)" — code가 없는 형식이라 상태 코드만 붙음 (Django는 항상 `file`을 보내므로 실제로는 안 생김) |
| GET으로 호출 | 405 | — |
| 추론 중 예외 | 500 `INFERENCE_FAILED` (12/14부터 JSON 오류 형식) | 502 `AI_BAD_RESPONSE` "(HTTP 500 INFERENCE_FAILED)" |
| `/predict` 5초 안에 응답 없음 | — | 504 `AI_TIMEOUT` |
| `/health` 2초 안에 응답 없음 | — | 504 `AI_TIMEOUT` (12/14 A-1) |
| 서버 꺼짐 | — | 503 `AI_SERVER_DOWN` |
| 그 밖의 요청 오류 (잘못된 `AI_SERVICE_URL` 등) | — | 502 `AI_BAD_RESPONSE` (12/14 추가, 전에는 500) |

- 확장자 제한(jpg·jpeg·png·bmp)은 Django 업로드(API-02)에서만 한다. FastAPI는 실제로 열리는지(`cv2.imdecode`)만 본다.
- 추론 시간(`inference_ms`, 원본 4848 × 2704, v4_1): GPU 13.0~13.2ms, 클라우드 CPU 465~749ms. Django timeout 5초보다 충분히 짧다 (김주한 12/8).

### AI-02. `/health`

```json
{"status": "ok", "model_key": "kimchi_yolo_v4_1s", "mode": "yolo", "device": "CPU"}
```

`device`는 GPU 또는 CPU. `mode`가 `dummy`면 `device` 없이 오고, `KIMCHI_MODEL_PATH`가 없거나 가중치를 못 읽어 가짜 결과를 돌려주는 상태다 (12/14). 시연·최종 점검 전에 `yolo`인지 먼저 본다.

## 7-1. 장치 API (Windows 촬영 서버, 12/30)

교안 16-03 STEP 6("AI 검사 버튼 한 번으로 새 사진 촬영")을 맞추려고 `win_camera.py`에 촬영 서버 모드를 더했다. 브라우저는 카메라를 직접 다룰 수 없어서, 같은 Windows PC에서 이 서버를 켜 두고 화면이 부른다.

| 항목 | 값 |
| --- | --- |
| 실행 | Windows PowerShell `& $py .\win_camera.py --usb --serve` (`C:\Users\<사용자>\edge16-03-win`) |
| 주소 | `http://127.0.0.1:18090` (이 PC 안에서만 받음) |
| 허용하는 화면 | `http://localhost:18000`, `http://127.0.0.1:18000` (CORS) |
| 인증 | 없음 (PC 밖에서 접속할 수 없음) |
| 저장 | 찍을 때마다 `photos\<촬영ID>\original.jpg`·`meta.json`, `photos\sent\<촬영시각_ID앞8자리>.jpg` |

### CAM-01. `GET /health`

응답 (200)

```json
{"status": "ok", "input": "auto"}
```

### CAM-02. `POST /shoot`

사진 한 장을 찍어 바로 돌려준다. 요청 본문은 없다.

| 결과 | 응답 |
| --- | --- |
| 성공 | 200, 본문 = JPG, 헤더 `X-Sent-File: 20261230_152833_4f01c03b.jpg`, `X-Shot-Id: <촬영 UUID>` |
| 촬영 실패 (카메라 없음 등) | 500 `{"error": "촬영 실패: 카메라 모델과 일련번호를 확인하세요. …"}` |
| 서버 꺼짐 | 연결 안 됨 → 화면에 "촬영 서버에 연결할 수 없습니다" |

- `X-Shot-Id`는 촬영 기록 번호이고, **검사 ID(job_id)와 다르다.** 검사 ID는 API-04가 새로 만든다 (교안 3-3 "단독 전송 시험용 ID와 검사 ID는 구분").

---

## 8. 검수 체크리스트

검수자 이름과 의견을 적어 주세요. 문제가 없으면 ✅, 고칠 점이 있으면 의견란에 적어 주세요.

| No | 확인할 것 | 검수자 | ✅ / 의견 |
| --- | --- | --- | --- |
| 1 | 화면 요소 → 기능 9개 + JWT 2개로 센 근거(1절)가 맞는가? 빠진 기능이 없는가? | | |
| 2 | `한글 설명`을 팀원이 직접 다시 썼는가? (2절) | | |
| 3 | 함수 이름과 URL이 괜찮은가? | | |
| 4 | `ImageView` 하나만 클래스로 묶는 것이 맞는가? (3절, path 12개) | | |
| 5 | Serializer fields에 필요 없는 컬럼이 없고, 02 데이터 정의서·05 Mart 컬럼명과 맞는가? (4절) | | |
| 6 | 성공·실패 상태 코드가 상황에 맞는가? (5절 요약) | | |
| 7 | 판정 기준: 전 클래스 0.5, 병해·갈변만 0.20으로 확정할 것인가? → ✅ 병해 0.20 / 나머지 0.50, `.env`로 변경 (12/9) | 전원 | ✅ |
| 8 | 이미 추론한 이미지를 다시 검사할 수 있게 할 것인가? [미정] | | |
| 9 | `class_all`을 "검출 총개수 + 문구"로 정의한 것이 맞는가? → ✅ 따로 유지, Figma에 칸 추가 (12/8) | | ✅ |
| 10 | 결과 박스를 브라우저(JS canvas)에서 그리는 것으로 괜찮은가? | | |
| 11 | 화면의 input·button id 이름이 괜찮은가? ((제안) 표시 확정) — `main_img` 표시 / `folder_open` 업로드로 나눔 ✅ (12/8) → 12/9 코드·실행 검증으로 확정 (6-2·6-3) | 권지현 | ✅ |
| 12 | ~~사용자 페이지에도 로그아웃 버튼을 둘 것인가?~~ → ✅ U-6-1에 둠 (12/8) | | ✅ |
| 13 | AI timeout 5초를 유지할 것인가? → ✅ 유지 (API 전체 GPU 96ms / CPU 207ms, 12/9). Jetson은 장비 없음 | 김도은·김주한 | ✅ |
| 14 | 더미 모드 결과를 DB에 저장할 것인가? [미정] — 12/14 재현: 지금은 저장됨 (API-04 ⚠ 주의 참고). 안: `kimchi_dummy` 키로 보내 502로 거절 (`feature/ai-service` b483780) 또는 Django가 `mode` 확인 / AI 서버 400을 Django 502로 바꾸는 것 → ✅ 유지, 원래 code를 메시지에 붙임 (12/14 A-2) | 김주한 | |
| 15 | 비밀번호 규칙 적용 [미정] / 오류 메시지 한국어 → ✅ `ko-kr` (12/10) | | |
| 16 | 삭제 정책 → ✅ 사용자·이미지·모델 PROTECT, 요청 → 결과 → 검출 CASCADE (12/10, migration 0010) | 전원 | ✅ |
| 17 | **[보류]** 장비 계정, 컨베이어 재개 방법, 10분 무요청 후 장치 다시 로그인 방법 / 가짜 장치 자동 검사 실험 / JWT 로그아웃 안내(V-4, 12/14) — 장치를 쓰지 않아 보류 (Device 12/10 삭제) | | |
| 18 | 이미지 목록 20장씩 나누기 → ✅ API 12/10(이동윤), 화면 U-5 이전·다음 12/14(권지현) | | ✅ |

### 코드에서 확인·수정할 것 (⚠)

| 항목 | 내용 | 담당 |
| --- | --- | --- |
| 세션 유지 시간 | ✅ 10분 (`SESSION_COOKIE_AGE=600`, `SESSION_SAVE_EVERY_REQUEST=True`) 반영 확인 (12/10) | 이동윤 |
| API-10·11 권한 | ✅ `AIHealthView`·`AIPredictView`에 `IsAuthenticated` 반영 확인 (12/10) | 이동윤 |
| `.env.example` | ✅ `INSPECT_THRESHOLD`·`INSPECT_THRESHOLD_BY_CLASS` 있음 / ✅ 12/15 `DEVICE_CODE` 지움 (이동윤 b1b5134) / `DB_*`(PostgreSQL)는 SQLite로 끝내기로 해서 넣지 않음 | 이동윤 |
| `docker-compose.yml` | ⚠ 12/14에도 DB 비밀번호가 파일에 그대로 있음 (`feature/drf-setup`) → `.env`로 옮기기. PostgreSQL 전환 전에 처리 | 이동윤 |
| README 5절 | ✅ 12/15 고침 (이동윤 9893fc5): health·predict는 로그인 필요(아니면 401), 이미지 아닌 파일은 502, `KIMCHI_MODEL_PATH` 안내 | 이동윤 |
| ~~장치 저장~~ | ~~업로드 때 `DEVICE_CODE`로 장치 찾기~~ → 12/10 Device 삭제 (migration 0010, 코드는 `[12/10 Device 삭제]` 주석으로 남김) | 권지현 |
| AI 오류 처리 | ✅ 12/14 그 밖의 `requests` 오류도 502로 (`ai_gateway/services.py`, 김도은 dea369d). ✅ A-1 health 대기 2초(`HEALTH_TIMEOUT_SEC`, 추론은 5초 그대로)·A-2 AI 오류 code를 502 메시지에 붙임 → drf-setup 반영 (김주한 f1be852, 12/14 17:28) | 김주한 |
| 실제 추론 시간 | ✅ 12/8 v4_1 GPU 13.0~13.2ms, 클라우드 CPU 465~749ms → timeout 5초 유지. Jetson은 장비 없음 | 김주한 |

## 부록. 김주한 님 문서(인증·인가 표)에 맞출 내용

12/7 팀 결정: 인증·API 명세는 백엔드 개발 담당(이동윤) 결정 기준. 김주한 님 문서가 참조한 `04_API명세서`·`07_공통개발규약`·`08_API.md v0.3`은 이 문서(v0.5)와 번호가 다르니 최신 기준을 확인한다.

| 김주한 님 문서 | 맞출 내용 |
| --- | --- |
| 전체가 JWT 전면 전환(B안) 기준 | **A안**: 화면은 세션, 장치·API는 JWT |
| `/api/auth/signup·login·refresh·me/` | 세션: `/accounts/signup·login·logout/`(kimchi) / JWT: `/api/accounts/token/`, `/api/accounts/token/refresh/` / me/ 없음 |
| 로그아웃 서버 API 없음 | 세션 로그아웃 `POST /accounts/logout/` 있음, JWT만 토큰 삭제 |
| `/dashboard/` 서버가 막지 않음(JS가 이동) | 서버가 세션으로 확인: 비로그인 → `/inspector/` 이동, 작업자 → 403 |
| 아이디 중복 400 `INVALID_INPUT` | 409 `USERNAME_TAKEN` |
| 로그인 실패 401 `LOGIN_REQUIRED` | 401 `LOGIN_FAILED` |
| 회원가입 "비밀번호 불일치 400" | 비밀번호 1번 입력(12/4) → 해당 없음 |
| health·predict 로그인 필요 | 같음 (반영) |
| 남의 이미지 추론 404, 관리자도 본인 이미지만 | 같음 (이미 구현) |
