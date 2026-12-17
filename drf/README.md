# drf — Django + DRF 서버 (포트 8000)

김치 이물 검사 서비스의 웹·API 서버다. 화면(사용자·관리자 페이지), 회원가입·로그인, 이미지 업로드·검사 요청, 통계, Bronze·Silver·Mart 데이터를 맡는다.
YOLO 추론은 하지 않는다. 검사는 `ai_service`(포트 8001)에 요청하고 결과로 판정(OK·NG·UNKNOWN)과 저장을 한다.

- 기준 코드: `feature/drf-setup` (12/15)
- 자세한 설계: `docs/01~09` (API는 `08_API명세서.md`, DB는 `06`·`07`, 규약은 `09`)
- 처음 세팅 순서(uv 설치, 가상환경, `.env`)는 루트 `README.md` 3절을 따른다.

## 1. 폴더 구조

```text
drf/
├─ config/            settings.py(설정), urls.py(주소 시작점)
├─ kimchi/            화면·업로드·검사·통계 (메인 앱)
│  ├─ models.py       User · UploadedImage · AIModel · InspectionJob · InferenceEvent · DetectionResult · MartSnapshot
│  ├─ views.py        화면 2개 + API (업로드·목록·검사·가입·로그인·로그아웃·통계)
│  ├─ serializers.py  입력 검사·응답 모양
│  ├─ bronze.py · silver.py · mart.py     Lakehouse 3단계
│  ├─ management/commands/  build_bronze · build_silver · build_mart
│  ├─ templates/kimchi/     inspector.html(사용자) · dashboard.html(관리자)
│  ├─ static/kimchi/        inspector.js · dashboard.js · style.css
│  ├─ migrations/           0001~0011 (수정 금지)
│  └─ tests.py
├─ accounts/          JWT 토큰 발급·재발급 (장치·API용)
├─ ai_gateway/        AI 서버 호출 (services.py) + 연결 확인 API
├─ sample_7_1.py · sample_demo.py         확인용 샘플 데이터
├─ load_data.py · load_requests.py        과부하 테스트
├─ requirements.txt · .env.example · manage.py
```

## 2. 환경변수 (`drf/.env`)

`.env.example`을 복사해서 쓴다. `.env`는 Git에 올리지 않는다.

| 이름 | 예시 | 설명 |
| --- | --- | --- |
| `SECRET_KEY` | (생성한 키) | 필수. 루트 README 3-2절 명령으로 만든다 |
| `DEBUG` | `True` | 개발 중에는 `True`. `False`면 `ALLOWED_HOSTS`가 비어 있어 화면이 열리지 않는다 |
| `AI_SERVICE_URL` | `http://127.0.0.1:8001` | AI 서버 주소 |
| `INSPECT_THRESHOLD` | `0.50` | 판정 기본 기준 (DB `threshold`에 저장되는 값) |
| `INSPECT_THRESHOLD_BY_CLASS` | `5:0.20` | 클래스별 예외 기준 (`class_id:기준`, 쉼표로 구분). 5 = 병해·갈변 |
| `DB_NAME` 등 `DB_*` | (PostgreSQL 전환 시) | 없으면 SQLite(`db.sqlite3`)를 쓴다. 7절 |

- `DEVICE_CODE`는 쓰지 않는다 (12/10 Device 테이블 삭제).
- 판정 기준 형식이 틀리면 서버가 시작할 때 오류로 멈춘다.

## 3. 실행

```bash
cd ~/subject13/4_Vison/drf          # 본인 저장소 위치
source .venv/bin/activate
python manage.py migrate            # 처음 한 번, 그리고 pull 뒤 migration이 늘었을 때
python manage.py runserver 8000
```

- AI 서버(`ai_service`)는 다른 터미널에서 따로 켠다. 가중치 경로 `KIMCHI_MODEL_PATH`를 넣지 않으면 더미 모드다 (`ai_service/README.md` 3절).
- `runserver`를 켤 때 오래 남은 검사 요청(PENDING)은 FAILED로 정리된다.

| 확인 | 주소 |
| --- | --- |
| 사용자 페이지 | http://127.0.0.1:8000/inspector/ |
| 관리자 페이지 | http://127.0.0.1:8000/dashboard/ (관리자 계정만) |

## 4. 주소(API) 목록

자세한 요청·응답은 `docs/08_API명세서.md`.

| ID | 메서드 | 주소 | 권한 | 하는 일 |
| --- | --- | --- | --- | --- |
| API-01 | GET | `/inspector/` | 누구나 | 사용자 페이지 (로그인하면 아이디·권한 표시, 관리자만 관리자 버튼) |
| API-02 | POST | `/inspector/images/` | 로그인 | 이미지 업로드 (form-data `folder_name`, `images`) |
| API-03 | GET | `/inspector/images/` | 로그인 | 내 이미지 목록. `?folder_name=` 선택, `?page=` 선택(20장씩, 없는 페이지 404 `PAGE_NOT_FOUND`) |
| API-04 | POST | `/inspector/inspect/` | 로그인 | 검사 요청 (`image_id`). 처음 201, 이미 검사한 이미지는 200 `already_inspected` |
| API-05 | POST | `/accounts/signup/` | 누구나 | 회원가입. 아이디 중복 409 `USERNAME_TAKEN` |
| API-06 | POST | `/accounts/login/` | 누구나 | 세션 로그인. 실패 401 `LOGIN_FAILED` |
| API-07 | POST | `/accounts/logout/` | 로그인 | 로그아웃 (세션) |
| API-08 | GET | `/dashboard/` | 관리자 | 관리자 페이지. 비로그인은 `/inspector/`로 이동, 작업자는 403 |
| API-09 | GET | `/dashboard/stats/` | 관리자 | 통계 (오늘·기간별 판정 수, 클래스별 검출, AI 서버 상태) |
| API-10 | GET | `/api/ai/health/` | 로그인 | AI 서버 연결 확인 |
| API-11 | POST | `/api/ai/predict/` | 로그인 | 이미지 1장을 AI 서버로 보내 검출 결과 확인 (저장 안 함, 연결 확인용) |
| API-12 | POST | `/api/accounts/token/` | 누구나 | JWT 발급 (`access`, `refresh`, `username`, `is_director`) |
| API-13 | POST | `/api/accounts/token/refresh/` | 누구나 | JWT 재발급 |
| 운영 | GET | `/health/` | 누구나 | Django 상태 확인 — PostgreSQL·Redis 연결 `ok`/`fail`, 하나라도 안 되면 503. 감시 도구용이라 로그인 없음 (12/17). API 번호는 미정 |

오류 응답 형식 (모든 API 공통):

```json
{"error": {"code": "LOGIN_REQUIRED", "message": "로그인이 필요합니다"}}
```

| HTTP | code | 상황 |
| --- | --- | --- |
| 400 | `FILE_REQUIRED` 등 | 입력 오류 |
| 401 | `LOGIN_REQUIRED` | 로그인 안 함 또는 토큰 만료 |
| 403 | `FORBIDDEN` | 작업자가 관리자 기능 호출 |
| 502 | `AI_BAD_RESPONSE` | AI 서버가 오류로 응답. 원래 code가 메시지 괄호에 붙는다 (예: "AI 서버 오류 응답 (HTTP 400 NOT_IMAGE)") |
| 503 | `AI_SERVER_DOWN` | AI 서버에 연결 안 됨 |
| 504 | `AI_TIMEOUT` | AI 서버가 시간 안에 응답 없음 (검사 5초, 상태 확인 2초) |

### 연결 확인 예 (12/15 확인)

`/api/ai/health/`·`/api/ai/predict/`는 로그인이 필요하다. 로그인 없이 부르면 401이다.

```bash
# 1) 토큰 받기 (계정은 미리 가입)
curl -s -X POST http://127.0.0.1:8000/api/accounts/token/ \
  -H "Content-Type: application/json" -d '{"username":"<아이디>","password":"<비밀번호>"}'

# 2) access 값을 넣어 호출
curl -H "Authorization: Bearer <access>" http://127.0.0.1:8000/api/ai/health/
curl -H "Authorization: Bearer <access>" -F "file=@<사진.jpg>" http://127.0.0.1:8000/api/ai/predict/
```

| 확인 | 기대 결과 |
| --- | --- |
| 토큰 없이 health·predict | 401 `LOGIN_REQUIRED` |
| health | 200 `{"status":"ok","model_key":"kimchi_yolo_v4_1s","mode":"yolo"…}` (가중치 없으면 `"mode":"dummy"`) |
| predict + 사진 | 200, `mode`·`detections` |
| predict + 이미지가 아닌 파일 | 502 `AI_BAD_RESPONSE` "AI 서버 오류 응답 (HTTP 400 NOT_IMAGE)" |
| predict, 파일 없음 | 400 `FILE_REQUIRED` |
| AI 서버를 끄고 health | 503 `AI_SERVER_DOWN` |

## 5. 로그인·권한

| 구분 | 방식 | 유지 시간 |
| --- | --- | --- |
| 화면 (브라우저) | 세션 (`/accounts/login/`) | 10분 동안 요청이 없으면 로그아웃 (`SESSION_COOKIE_AGE=600`) |
| API·장치 | JWT (`Authorization: Bearer <access>`) | access 5분, refresh 10분 (재발급할 때마다 새 refresh) |

- 권한은 `User.is_director`(관리자 여부) 하나다. 매 요청마다 DB에서 읽으므로 권한을 바꾸면 새로고침만으로 반영된다.
- 사용자는 자기가 올린 이미지만 보고 검사할 수 있다 (관리자도 같다). 남의 이미지는 404 `IMAGE_NOT_FOUND`.
- JWT 로그아웃은 서버가 토큰을 끊지 않는다. 장치 연결 때 쓸 안내 코드는 `views.py`의 `logout_view`에 `[장치 연결 시 해제, V-4]` 주석으로 막아 두었다.

## 6. 판정 규칙

- AI 서버는 신뢰도 0.10 이상 검출만 돌려준다. 판정은 Django가 한다 (`views.py` `_parse_detections`·`_decide`).
- 기준을 넘은 검출이 있으면 NG, 0.10~기준 미만만 있으면 UNKNOWN, 없으면 OK.
- 기준: 병해·갈변(class 5) 0.20, 나머지 0.50 (`.env`의 판정 기준 2줄).

## 7. 데이터베이스

| 상태 | 설정 |
| --- | --- |
| 기본 | SQLite `drf/db.sqlite3` (`.env`에 `DB_NAME` 없음) |
| PostgreSQL | `.env`에 `DB_NAME`·`DB_USER`·`DB_PASSWORD`·`DB_HOST`·`DB_PORT`를 넣으면 전환 |

- 루트 `docker-compose.yml`의 PostgreSQL은 `5433` 포트로 열린다. 코드 기본값은 `5432`이므로 `DB_PORT=5433`을 꼭 넣는다.
- migration `0001~0011`은 이미 적용된 파일이라 고치지 않는다. `makemigrations`는 팀 합의 뒤에만 한다.
- 0010(Device 삭제)은 데이터가 있으면 되돌릴 수 없다. 큰 pull·migrate 전에는 `db.sqlite3`를 복사해 둔다 (복사본은 Git에 올리지 않는다).

## 8. Lakehouse (Bronze → Silver → Mart)

하루 단위로 차례대로 만든다. 기본 날짜는 어제(KST). 결과는 `drf/lake/`(Git 제외).

```bash
python manage.py build_bronze --date 2026-12-14     # 운영 DB → JSONL 원본
python manage.py build_silver --date 2026-12-14     # Bronze → 정제한 Parquet
python manage.py build_mart --start 2026-12-08 --end 2026-12-14   # Silver → 날짜별·클래스별 집계 + 검증 V1~V9
```

| 단계 | 결과 | 검증 |
| --- | --- | --- |
| Bronze | `lake/bronze/YYYYMMDD/` JSONL 4개 + `_manifest.json` | DB 건수 = 파일 줄 수 |
| Silver | `lake/silver/YYYYMMDD/` Parquet 2개 + `_manifest.json` | S1~S5 |
| Mart | `lake/mart/<실행시각>/` Parquet 2개 + `MartSnapshot` 1줄 | V1~V9 (하나라도 FAIL이면 명령이 오류로 끝남) |

- 이미 만든 날짜를 다시 만들 때는 `--force`. Bronze의 `--force`는 아직 끝나지 않은 오늘 날짜도 허용하므로 주의한다.
- `build_mart` 기간은 최대 366일. Silver가 없는 날이 있으면 그날은 0으로 채우고 경고한다 (검증 V1 등이 FAIL할 수 있다).
- 관리자 통계 화면은 Mart가 아니라 운영 DB를 바로 읽는다. 두 숫자가 같은지는 V8·V9로 확인한다.

## 9. 테스트·샘플 데이터

```bash
python manage.py check
python manage.py makemigrations --check --dry-run   # "No changes detected"여야 한다
python manage.py test kimchi accounts ai_gateway    # 12/15 기준 12개 OK
```

| 파일 | 용도 | 실행 |
| --- | --- | --- |
| `sample_7_1.py` | 07 문서 7-1 검증용 작은 샘플 | `python manage.py shell < sample_7_1.py` |
| `sample_demo.py` | 관리자 페이지 확인용 최근 7일 가짜 데이터 | `python manage.py shell < sample_demo.py` |
| `load_data.py` | 과부하 테스트 1: 검사 결과 대량 입력 (기본 10만 건) | `python manage.py shell < load_data.py` |
| `load_requests.py` | 과부하 테스트 2: 통계 API 동시 호출 (127.0.0.1만) | 서버를 켠 뒤 `python load_requests.py` |

- 샘플·과부하 데이터는 본인 PC 개발 DB에서만 넣는다. 각 파일 위쪽 주석에 지우는 방법이 있다.

## 10. 문제 해결

| 증상 | 원인 | 조치 |
| --- | --- | --- |
| `KeyError: 'SECRET_KEY'` | `.env`가 없거나 키가 비어 있음 | 2절대로 `.env` 작성 |
| 화면이 400 Bad Request | `DEBUG=False`라 `ALLOWED_HOSTS`가 비어 있음 | 개발 중에는 `.env`에 `DEBUG=True` |
| `no such table` / `NOT NULL constraint failed: ...device_id` | pull 뒤 migrate를 안 함 | `python manage.py migrate` |
| 401 `LOGIN_REQUIRED` | 로그인 안 함, 세션 10분 지남, access 토큰 5분 지남 | 다시 로그인하거나 토큰 재발급 |
| 관리자 페이지가 403 | 작업자 계정 | 관리자 계정으로 로그인 (`is_director`) |
| 검사 503 `AI_SERVER_DOWN` | AI 서버가 꺼짐 | `ai_service`에서 uvicorn 실행 |
| 검사 결과가 항상 같은 3개 | AI 서버가 더미 모드 | `KIMCHI_MODEL_PATH` 넣고 AI 서버 재시작 |
| 502 "(HTTP 400 NOT_IMAGE)" | 이미지가 아닌 파일 | jpg·png로 다시 보냄 |
| `address already in use` (8000) | 이미 켜진 runserver | 그 터미널에서 Ctrl+C, 또는 `pkill -f "manage.py runserver"` |
| 명령을 쳤는데 `ModuleNotFoundError` | 가상환경이 꺼져 있거나 다른 가상환경 | `drf/`에서 `source .venv/bin/activate` (`ai_service`와 가상환경이 다르다) |

## 11. GitHub에 올리지 않는 것

- `.env` (비밀키), `db.sqlite3`와 그 복사본, `media/`(업로드 이미지), `lake/`(Bronze·Silver·Mart 결과)
- `.venv/`, 로그 파일
