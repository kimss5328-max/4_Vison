# 11. Edge AI 및 장비 연동 보고서

김치 이물 검사 · 4조 · **최종 산출물** · 기준일 2026-12-31 · 기준 코드 `feature/edge16-pi-api` 00a29a0 · 정리 권지현

15~16회차(12/29~12/30)에 AI 추론을 PC에서 엣지 장비(Jetson)로 옮기고, Raspberry Pi 신호등과 Windows 카메라 촬영을 기존 검사 흐름에 붙인 결과를 정리한다.

- 원래 문서 (`docs/작업문서/`): `15_장비세팅기록.md`, `16_Jetson_FastAPI_배포기록_김성섭.md`, `16_Jetson_PC비교_권지현.md`, `16_엣지연동_계획서.md`, `16_엣지연동_실행가이드.md`, `16_팀작업정리_1230.md`
- 장비 IP·계정 비밀번호·토큰은 적지 않는다 (`<JETSON_IP>`, `<PI_IP>`). 김치 사진이 보이는 그림은 넣지 않는다.
- 실제로 한 범위만 적는다. 교안의 GPIO 신호등은 **웹 신호등**으로 대신했고, 카메라 실제 촬영은 **장치 도착 뒤** 시험한다.

## 목차

- [수정 내역](#수정-내역)
- [1. 장비 구성 및 연동 구조](#1-장비-구성-및-연동-구조)
- [2. Jetson AI 추론](#2-jetson-ai-추론)
- [3. Raspberry Pi 신호등](#3-raspberry-pi-신호등)
- [4. 카메라 촬영 후 검사](#4-카메라-촬영-후-검사)
- [4-4. 검사 데이터 → Lakehouse → 품질 대시보드 (16-4)](#4-4-검사-데이터--lakehouse--품질-대시보드-16-4)
- [5. 장비별 성능 비교 및 한계](#5-장비별-성능-비교-및-한계)
- [필수 증명 자료](#필수-증명-자료)

## 수정 내역

| 날짜 | 수정 내용 | 작성자 |
| --- | --- | --- |
| 2026-12-30 | 최초 작성: 1~5절, 증명 자료 01~06 (15회차 장비 세팅, 16회차 Jetson 배포·PC 비교·Worker 연결·Pi 신호등·카메라 버튼) | 정리: 권지현 / 자료: 김성섭(Jetson 세팅·배포, 2절), 권지현(PC 비교·Pi·카메라 버튼, 2~4절), 이동윤(API-16, Jetson 검사), 김도은(Pi AI 서버 측정·엣지 모니터링, 5절) |
| 2026-12-31 | 4-3 카메라 통합 검증 결과(정상·이물·촬영 실패·AI 통신 실패, 같은 검사 ID 다섯 곳), 3-3 Pi 결과 색 확인, 4-1 센서 ROI, 2-2 FPS, 1-1 컨베이어 행, 필수 증명 자료를 목록 번호(01~06)에 맞춰 정리 | 정리: 권지현 / 자료: 권지현(카메라 시험·그림), 김도은(하드웨어 사진) |
| 2026-12-31 | 4-4 검사 데이터 → Lakehouse(Bronze·Silver·Gold) → 품질 대시보드 자동 반영 (교안 16-4), 증명 자료 07 | 정리: 권지현 / 자료: 권지현(Celery Beat 작업·통계 API Gold 읽기·대시보드 자동 갱신 코드, 시험). Bronze·Silver·Mart 계산 코드는 김성섭·김도은 (변경 없음) |
| 2026-12-31 | 4-3 팀원 4명 결과 표, 5-4 한계에 밝기·병해 관찰과 화면 포트 차이 | 정리: 권지현 / 자료: 김성섭, 이동윤, 김도은 (Drive 카메라통합검증 그림) |
| 2026-12-31 | 5-4 한계에 인쇄 샘플(명도·채도·화질) 한계 명시, 벨트 정지 문장 삭제 | 정리: 권지현 |

---

## 1. 장비 구성 및 연동 구조

### 1-1. 장비와 담당

| 장비 | 수량 | 담당 | 하는 일 |
| --- | --- | --- | --- |
| Jetson (aarch64, R36.4.4 / JetPack 6.2.1) | 팀 공용 1대 | 김성섭 | FastAPI AI 서버 (`team-edge-ai:onnx`, 8001) |
| Raspberry Pi 4 | 각자 1대 | 각자 | 웹 신호등 (검사 결과 초록·빨강) |
| 다흥카메라 ME2S-2440-16U3C | 각자 Windows PC | 각자 | 사진 촬영 (USB 3.0, 12/31 시험) |
| 컨베이어 벨트 | 실습실 설비 | 현장 담당자 | 인쇄물(정상·이물)을 카메라 아래로 이동 |
| 내 PC (WSL, minikube `kimchi-k8s`) | 각자 | 각자 | Django·Worker·DB·Redis (12번 보고서 4절) |

### 1-2. 연동 구조

```mermaid
flowchart LR
    CAM["Windows 촬영 서버<br/>win_camera.py --serve<br/>127.0.0.1:18090"] -->|"① JPG"| WEB["검사 화면<br/>camera_btn"]
    WEB -->|"② 업로드 API-02<br/>③ 검사 API-04"| DJ["Django<br/>port-forward 18000"]
    DJ --> RQ["Redis"] --> WK["Worker"]
    WK -->|"④ /predict<br/>AI_SERVICE_URL"| JT["Jetson FastAPI<br/>&lt;JETSON_IP&gt;:8001"]
    WK --> DB["PostgreSQL"]
    PI["Raspberry Pi 신호등<br/>app.py 8080"] -->|"⑤ GET /api/jobs/<br/>SSH 터널 18000"| DJ
    PC["PC 브라우저<br/>127.0.0.1:18080"] -->|"SSH 터널"| PI
```

| 번호 | 연결 | 방식 |
| --- | --- | --- |
| ① | 촬영 서버 → 검사 화면 | 브라우저가 `POST /shoot`로 JPG를 받음 (04 CAM-02) |
| ②③ | 검사 화면 → Django | 기존 업로드·검사 API 그대로 (`folder_name` `camera`) |
| ④ | Worker → Jetson | Worker 환경변수 `AI_SERVICE_URL`만 `http://<JETSON_IP>:8001`로 바꿈. API 모양은 같음 |
| ⑤ | Pi → Django | 1초마다 최근 검사 결과 조회 (API-16, 조회 전용 토큰). Pi가 PC에 직접 못 들어오므로 SSH 터널 `-R 18000:18000 -L 18080:8080` |

### 1-3. 사용 포트

| 포트 | 어디 | 용도 |
| --- | --- | --- |
| 8001 | Jetson | AI 서버 |
| 18000 | 내 PC | Django (`k port-forward`) |
| 18090 | Windows | 카메라 촬영 서버 |
| 8080 / 18080 | Pi / 내 PC | 신호등 서버 / 터널로 본 신호등 화면 |
| 19090 · 13000 | 내 PC | Prometheus · Grafana (선택) |

### 1-4. 15회차 장비 세팅

| 장비 | 확인값 | 기록 |
| --- | --- | --- |
| Raspberry Pi (권지현) | Pi OS 64-bit, 호스트 `rpi13-11`, `wlan0` UP, SSH active·enabled, Wi-Fi 자동 연결 | `15_장비세팅기록.md` 2절 |
| Jetson (김성섭) | aarch64, R36.4.4, Docker arm64, 디스크 남은 4.1GB (12/29) | `15_장비세팅기록.md` 3절 |

## 2. Jetson AI 추론

### 2-1. 배포 (김성섭)

| 항목 | 값 |
| --- | --- |
| 모델 | `kimchi_yolo_v4_1s.onnx` (11MB, 12/28 ONNX 변환 `bea71da`) |
| 이미지 | `team-edge-ai:onnx` (ARM64, 389MB), 컨테이너 `team-edge-ai` |
| 추론 | ONNX Runtime, CPU (GPU·TensorRT 미검증) |
| ONNX를 고른 이유 | Jetson 여유 2.7GB에 PyTorch 이미지(풀린 크기 2.57GB)는 안 들어감. ONNX는 배포 뒤에도 2.3GB 남음 |
| 모델 취급 | 모델 파일은 Git·이미지에 넣지 않고 `-v models:/models:ro`로 연결 (NDA) |

### 2-2. Worker를 Jetson으로 연결

```bash
k -n kimchi set env deployment/worker AI_SERVICE_URL="http://<JETSON_IP>:8001"   # <JETSON_IP>는 실제 값으로
k -n kimchi rollout status deployment/worker
```

- 클러스터 안 FastAPI는 지우지 않았다 (되돌리기용). 연결 뒤 PC 내부 AI 서버 로그는 0건이었다.
- 처리 속도: Jetson 추론 평균 699.3ms → **약 1.4 FPS** (추론만, 한 번에 1장). 카메라 검사 1건 전체는 약 0.92~1.1초 (4-3).
- 같은 검사 ID가 Worker 로그·Jetson 로그·DB 세 곳에 남는 것을 확인했다 (김성섭 `5acfcb3a-…`, 권지현 `13c6f960-…`).

### 2-3. 팀원별 연결 결과 (12/30)

| 팀원 | AI 서버 | 결과 |
| --- | --- | --- |
| 김성섭 | Jetson | 정상 OK(0개), 이물 NG(6개). 같은 ID 세 곳 확인 |
| 권지현 | Jetson | 화면 버튼 검사 NG(6개), 추론 700.3ms. Worker 로그·DB 확인 |
| 이동윤 | Jetson | 정상 OK(0개, total 1078.5ms), 이물 NG(5개, total 1032.2ms) |
| 김도은 | Jetson | 이물 NG(17개, total 894.4ms), 이물 NG(3개, total 937.3ms). 12/30에는 자기 Raspberry Pi에 같은 ONNX 서버를 올려서도 시험 (5-2) |
| 김주한 | — | 12/30 결석 |

검출 개수가 사람마다 다른 것은 검사한 사진이 달라서다. 같은 사진은 PC와 Jetson의 검출이 같았다 (5-1).

## 3. Raspberry Pi 신호등

### 3-1. 구성

| 항목 | 값 |
| --- | --- |
| 파일 | `edge16-light/result_rules.py`, `app.py`, `index.html` (교안 16-02 부록 A, 커밋 `3aa5060` 권지현) |
| 읽는 곳 | `JOBS_URL` (기본 `http://127.0.0.1:18000/api/jobs/`), `JOBS_TOKEN` Bearer |
| 서버 API | `GET /api/jobs/` 최신 10건 `id`·`status`·`decision` (API-16, `434d94b` 이동윤, 시험 `RecentJobsTest`) |
| 토큰 | K8s Secret `kimchi-secret`의 `PI_READ_TOKEN`. 문서·그림·Git에 넣지 않음 |
| 바꾼 것 | 교안은 실패를 `FAILURE`로 받지만 우리 DB는 `FAILED` → 둘 다 받게 `result_rules.py` 수정 |
| GPIO | 쓰지 않음. 브라우저 화면 신호등으로 대신 |

### 3-2. 신호등 규칙

| 최근 검사 | 화면 |
| --- | --- |
| `SUCCESS` + `OK` | 초록 |
| `SUCCESS` + `NG` | 빨강 |
| `PENDING` · `RUNNING` | 대기 |
| `FAILED` · `FAILURE` · 연결 오류 | 오류 표시 |

### 3-3. 세팅 결과 (권지현, 12/30)

| 순서 | 확인 | 결과 |
| --- | --- | --- |
| 1 | 파일 3개 전송 (sha256 비교) | OK ×3 |
| 2 | SSH 터널 (`-R 18000:18000 -L 18080:8080`) | 연결 |
| 3 | Pi 신호등 서버, PC에서 `127.0.0.1:18080` | 응답 |
| 4 | Pi에서 `/api/jobs/` 200, 신호등 WAITING → 결과 색 | ✅ 12/31: `WAITING` → `RUNNING` → `OK`, 카메라 검사 OK 초록·NG 빨강·AI 통신 실패 오류 (4-3) |

막혔던 것: 터널이 꺼져 있으면 `URLError`·18080 연결 거부, 터널은 있는데 Django port-forward가 꺼져 있으면 `connect_to 18000 failed`, Django를 다시 시작하면 port-forward도 다시 켜야 함 (`ConnectionResetError`). 자세한 표는 `16_엣지연동_실행가이드.md` 문제 해결.

## 4. 카메라 촬영 후 검사

### 4-1. 방식

교안 16-03 STEP 6 "AI 검사 버튼 한 번으로 새 사진 촬영·추론"을 **DB와 Django API를 바꾸지 않고** 만들었다.

| 부분 | 내용 | 담당 |
| --- | --- | --- |
| Windows 촬영 서버 | 교안 `win_camera.py`에 `--serve` 추가. `127.0.0.1:18090`, `POST /shoot` → JPG(`X-Sent-File`, `X-Shot-Id`), `GET /health`. 사진은 `photos\sent\촬영시각_ID앞8자리.jpg`. 저장소에는 넣지 않음 | 권지현 |
| 검사 화면 | `camera_btn` "카메라 촬영 후 검사", `camera_msg` 안내 (05 U-12). 촬영 → 업로드(`folder_name` `camera`) → 자동 선택 → 기존 AI 추론. 기존 업로드 버튼은 그대로 (추가만 83줄) | 권지현 (`3fbbc45`·`00a29a0`) |
| 브라우저 허용 | 촬영 서버가 `localhost:18000`·`127.0.0.1:18000`만 허용 (CORS, PNA 헤더) | 권지현 |
| 센서 ROI (12/31) | 교안 16-03 2-4 방식: 찍기 전에 카메라 센서에 ROI 설정. Galaxy Viewer Common 탭 값 그대로 `DEFAULT_ROI = (1216, 1336, 2984, 1848)` (OffsetX, OffsetY, Width, Height). 전송 사진 1920×1189 | 권지현 |

### 4-2. 시험 조건 (12/31, 권지현 PC)

| 항목 | 값 |
| --- | --- |
| 입력 | 수업에서 출력한 정상·이물 컬러 인쇄물을 컨베이어 장비에 올려 실시간 촬영, 버튼 한 번에 한 장 |
| 카메라 | ME2S-2440-16U3C, 센서 ROI 2984×1848, 노출 3000us, Gain 12dB |
| 실행 | 촬영 서버 `win_camera.py --usb --serve`, Django port-forward, Pi 터널·신호등 (`16_엣지연동_실행가이드.md` 3장) |
| AI 서버 | Jetson `team-edge-ai:onnx` (Worker `AI_SERVICE_URL` = `http://<JETSON_IP>:8001`) |

### 4-3. 통합 검증 결과

**이미지 입력 → AI 추론 → 판정 → 장비 동작**

| 시험 | 검사 ID | 촬영 파일 | 화면 판정 | 검출 (기준 통과) | Pi 신호등 | 시간 |
| --- | --- | --- | --- | --- | --- | --- |
| 정상 | `0dff9340-…` | `20261231_123245_0820989e.jpg` | **OK** | 없음 | 초록 (12:32:48) | 전체 917.8ms · 추론 734.5ms |
| 이물 | `c1696e80-…` | `20261231_123432_415b62a4.jpg` | **NG** | 나뭇잎·종이류 5개 (0.96~0.65), 병해·갈변 0.10은 기준 미달 | 빨강 (12:34:34) | 전체 929.2ms · 추론 741.2ms |

**같은 검사 ID가 남은 곳**

| 곳 | 정상 `0dff9340` | 이물 `c1696e80` | 그림 |
| --- | --- | --- | --- |
| Windows 촬영 | `photos\sent\…_0820989e.jpg`, `meta.json` (센서 ROI 기록) | `…_415b62a4.jpg`, `meta.json` | 02, 07 |
| 검사 화면 | OK, 검출 없음 | NG, 이물 5개 (기준 미달 1개) | 03, 04 |
| Worker 로그 | `ai_done` → `task_success` OK, detections 0 | `task_success` NG, detections 6 (기준 미달 포함) | 06 |
| DB | SUCCESS · OK | SUCCESS · NG, 검출 6줄 (`is_valid` t 5, f 1) | 05 |
| Pi 신호등 | OK · 정상 (같은 ID) | NG · 불량 (같은 ID) | 03, 04 |
| Jetson 로그 | 미수집 (Worker `inference_ms` 734.5ms로 Jetson 추론 확인) | 미수집 (741.2ms) | — |

Windows `meta.json`의 `job_id`는 촬영 번호라 Django 검사 ID와 다르다. 두 번호는 촬영 파일 이름(`…_415b62a4.jpg`)으로 이어진다.

**팀원 4명 결과 (12/31, 같은 카메라 1대를 돌려 씀)**

| 팀원 | 정상 | 이물 | Jetson 추론 (이물) | 같은 검사 ID 확인 |
| --- | --- | --- | --- | --- |
| 권지현 | `0dff9340` OK | `c1696e80` NG (나뭇잎·종이류 5) | 741.2ms (Worker) | Windows·화면·Worker·DB·Pi |
| 김성섭 | `2a758f0b` OK | `78061b91` NG (나뭇잎·종이류 5) | 729.9ms | Windows·Django·Worker·DB·Pi·Jetson |
| 이동윤 | `d471c55e` OK | `5a5d1075` NG (나뭇잎·종이류 5, 기준 미달 2) | 762.0ms | Windows·Django·Jetson·화면·Pi |
| 김도은 | `5d4678ba` OK | NG 5건 (나뭇잎·나뭇가지·벌레·플라스틱), `62522936` 추적 | 788.7ms | Windows·Django·Worker·DB·Jetson·Pi |

- 4명 모두 정상 OK·초록, 이물 NG·빨강이 같은 검사 ID로 나왔다. Jetson 추론 730~790ms.
- Windows 촬영 파일 크기 = Jetson `predict_received bytes` (김성섭 716,152, 김도은 751,409) → 찍은 사진이 그대로 Jetson까지 감.
- 팀원별 자세한 결과와 그림: `docs/작업문서/16_카메라통합검증_팀종합_1231.md`, `16_카메라통합검증_<이름>_1231.md` (김주한 휴가)

**통신 실패 및 오류 처리**

| 상황 | 결과 | 처리 |
| --- | --- | --- |
| AI 서버 연결 실패 (12/31 10:39, Worker 주소가 `<JETSON_IP>` 글자 그대로) | 검사 `0afe99b9-…` FAILED, `error_code` `AI_SERVER_DOWN`, 0.1초 만에 실패 | 화면 실패 표시, Pi 신호등 "오류 · 검사 실패 · Worker와 Jetson 로그를 확인하세요" (그림 08). 주소를 실제 IP로 고친 뒤 정상 |
| 촬영 서버 꺼짐 | 화면 "촬영 서버에 연결할 수 없습니다…" | 검사 요청을 보내지 않음 (12/30 확인) |
| Pi 터널·Django 끊김 | Pi `URLError` → `ERROR … SSH와 포트를 확인하세요` | 터널·port-forward 다시 켜면 `WAITING`으로 돌아옴 |
| 카메라 촬영 실패 (12/31, 카메라 USB 분리 후 버튼) | 화면 "촬영 실패: 카메라 모델과 일련번호를 확인하세요…" | 업로드·검사 요청을 보내지 않음 → 새 검사 없음, Pi 신호등은 직전 결과(`c1696e80` NG) 유지 (그림 09) |

### 4-4. 검사 데이터 → Lakehouse → 품질 대시보드 (16-4)

카메라 검사 1건이 DB에 저장되면 1분 안에 Bronze → Silver → Gold(Mart)가 다시 만들어지고, 관리자 대시보드가 Gold를 읽어 저절로 바뀐다.

| 단계 | 저장 위치 · 형식 | 구현 |
| --- | --- | --- |
| 촬영 | Windows `photos\sent\*.jpg` | `win_camera.py` (4-1) |
| 검사 이력·결과 | PostgreSQL (InspectionJob·InferenceEvent·DetectionResult) | 기존 검사 파이프라인 |
| Bronze | `lake/bronze/YYYYMMDD/*.jsonl` | 기존 `build_bronze` (김성섭) |
| Silver | `lake/silver/YYYYMMDD/*.parquet` | 기존 `build_silver` (김성섭) |
| Gold | `lake/mart/<실행시각>/daily_*_summary` + `MartSnapshot` 1줄 | 기존 `build_mart`, 검증 V1~V9 (김도은·김성섭) |
| **주기 실행 (12/31)** | Celery Beat 60초마다 `kimchi.refresh_lakehouse` | `kimchi/lakehouse.py`, Worker `-B`. 기간 = 대시보드와 같은 오늘까지 30일. 오늘은 매번 다시 만들고 지난날은 없을 때만. 새 결과가 없으면 건너뜀 (`lakehouse_skipped`) |
| **통계 API (12/31)** | `/dashboard/stats/` | 최신 Gold가 기간이 같고 검증 통과면 Gold 파일을 읽음 (`source: "gold"`, 갱신 시각). 아니면 운영 DB (`source: "db"`) |
| **대시보드 (12/31)** | `/dashboard/` | 30초마다 다시 불러옴, 머리글에 "Gold 기준 · 갱신 시각 · 결과 N건" |

**결과 (12/31, 권지현 PC, 이미지 `kimchi-drf:edge16-1231`)**

| 시각 | 사건 | Gold | 오늘 Bronze·Silver | 30일 결과 = Gold 합계 | 검증 |
| --- | --- | --- | --- | --- | --- |
| 13:12:39 | Beat 시작 | — | — | — | — |
| 13:13:40 | 첫 갱신 (30일치 생성, 720ms) | snapshot 1 | 12 · 12 | 126 = 126 | PASS |
| 13:21:46 · 13:21:54 | 버튼 검사 2건 (샘플 `ng_01`, 새 이름 `20261231_132146_844faf84.jpg`, `…_132154_02edfef9.jpg`) | | | | |
| 13:22:39 | 갱신 (132ms) | snapshot 2 | 14 · 14 | 128 = 128 | PASS |
| 13:23:03 | 버튼 검사 1건 (샘플 `ok_01`, `20261231_132303_1ca4fba0.jpg`) | | | | |
| 13:23:39 | 갱신 | snapshot 3 | 15 · 15 | 129 | — |

- 대시보드는 새로고침 없이 "Gold 기준 · 13:23:39 갱신 · 결과 129건", 오늘 검사 **12 → 15**건으로 바뀌었다 (그림 `16_gold_02_dashboard.png`).
- 카메라 장치는 이때 쓰지 못해, 12/31에 카메라로 찍어 둔 사진(NG `…_415b62a4.jpg`, OK `…_0820989e.jpg`)을 `samples\ng_01.jpg`·`ok_01.jpg`로 복사하고 촬영 서버 샘플 모드(`--sample ng_01 --serve`)로 다시 넣었다. 버튼을 누를 때마다 새 이름으로 올라가 새 검사가 생기며, 버튼 → 업로드 → 검사 흐름은 카메라와 같다 (그림 `16_gold_00_sample_serve.png`). 검사 3건 → Gold 126 → 129.
- 테스트 `LakehouseRefreshTest` 2개 추가 (검사 1건 → Gold +1, 대시보드가 Gold를 읽음). 전체 49개 통과.
- 한계: Beat를 Worker에 `-B`로 붙였으므로 Worker를 2개 이상으로 늘리면 Beat Deployment를 따로 둬야 한다. Gold는 운영 DB와 같은 집계 함수라 숫자가 같고(V8·V9), 대시보드가 Gold를 못 읽으면 운영 DB로 보여 준다.

## 5. 장비별 성능 비교 및 한계

### 5-1. PC와 Jetson (같은 사진, 데우기 뒤 3회 평균, 권지현)

| 사진 | PC 추론 | Jetson 추론 | 배 | 검출 |
| --- | --- | --- | --- | --- |
| 이물 | 140.0ms | 699.3ms | 약 5배 | 같음 (6개, NG) |
| 정상 | 108.0ms | 550.4ms | 약 5배 | 같음 (0개, OK) |

김성섭 1회 측정도 PC 141~151ms / Jetson 710~770ms로 같은 경향이다.

### 5-2. Raspberry Pi를 AI 서버로 (김도은)

| 모델 | 추론 | 결과 |
| --- | --- | --- |
| ONNX | 2.7초 (검사 전체 3.0초) | 성공 |
| PyTorch `.pt` | 8.4초 | Django 대기 시간 `TIMEOUT_SEC` 5초에 걸려 실패 |

### 5-3. 모니터링 (김도은, 10번 보고서 6절)

Prometheus `fastapi-edge` job과 Grafana P6b "엣지 AI 서버 상태" 패널, AL-03b "엣지 AI 서버 꺼짐" 알림을 추가했다 (`fefdaee`). Grafana·Prometheus는 선택 사항이다.

### 5-4. 한계

- Jetson은 CPU 추론이라 PC보다 약 5배 느리다. GPU·TensorRT는 시험하지 않았다.
- Jetson은 팀 공용 1대라 동시에 여러 명이 검사하면 기다린다 (AI 서버는 한 번에 1장).
- Pi 신호등은 GPIO 대신 웹 화면이다.
- **인쇄 샘플 한계**: 실제 김치가 아니라 **컬러 인쇄한 샘플 이미지**를 컨베이어 장비에 올려 카메라로 실시간 촬영했다. 인쇄물의 명도·채도·화질(인쇄 해상도, 종이 반사, 색 재현)이 원본 학습 사진과 달라, 이물질 검출 개수·신뢰도와 병해·갈변 판정에 한계가 있다. 이번 결과는 장비 연동(촬영 → 추론 → 판정 → 신호등) 확인용이며, 모델 성능은 원본 사진으로 평가한 09번 보고서 기준을 따른다.
- **조명·노출에 따라 병해·갈변 검출이 크게 달라진다** (김도은: 같은 갈변 인쇄물이 밝을 때 병해·갈변 7개, 어두울 때 1개). 현장에서는 조명과 노출(현재 3000us, Gain 12dB)을 고정해야 한다.
- 팀원마다 검사 화면 포트(18000·18001·18010)와 `win_camera.py` 판이 달라, 촬영 서버의 허용 주소를 각자 맞췄다. 최종에는 한 판으로 맞춘다.
- 카메라 시험은 정상 1건·이물 1건이다. 2504로 시작하는 이물 인쇄물 8장 전체의 정답 비교는 하지 않았다.
- Jetson 로그는 이번 카메라 검사에서 따로 모으지 않았다 (Worker 로그의 추론 시간으로 대신 확인).
- AL-03b 알림 규칙은 저장소 파일에 없고 김도은 Grafana 화면에만 있다.

---

## 필수 증명 자료

| 번호 | 증명 자료 (목록 기준) | 위치 |
| --- | --- | --- |
| 01 | 실제 하드웨어 구성 사진 | ✅ 아래 그림 (김도은 자리 장비 사진 대표 사용. 벨트 위 인쇄 샘플·화면 속 배추 이미지·사람 얼굴은 가림) |

![실제 하드웨어 구성: 컨베이어 장비 위 산업용 카메라, 뒤로 검사 화면·Pi 신호등 화면](img/11_hw_01_setup.jpg)

| 02 | 장비 연결 및 데이터 전달 구성도 | 1-2 연결 구조 그림 |
| 03 | Jetson AI 추론 결과 | `img/16_jetson_01~05`, 2-3 |
| 04 | Raspberry Pi 장비 제어 결과 | `img/16_camera_03_ok_screen_pi.png`, `img/16_camera_04_ng_screen_pi.png`, `img/16_camera_08_ai_down_pi.png`, `img/16_camera_09_shoot_fail.png` |
| 05 | 장비별 성능 측정 결과 | 5-1·5-2 표, 4-3 시간 |
| 07 | (16-4) 검사 → Lakehouse → 대시보드 자동 반영 | `img/16_gold_00_sample_serve.png`, `img/16_gold_01_worker_log.png`, `img/16_gold_02_dashboard.png` |
| 06 | 컨베이어 벨트 통합 동작 | 시연 영상 대신 단계별 그림: 촬영(`16_camera_01·02·07`) → 화면·Pi(`03·04`) → Worker(`06`) → DB(`05`) |

**15·16회차 장비·Jetson**

| 15_jetson_01_env_disk.png | 15_rpi_01_network.jpg | 15_rpi_02_ssh_wifi.jpg |
| --- | --- | --- |
| ![](img/15_jetson_01_env_disk.png) | ![](img/15_rpi_01_network.jpg) | ![](img/15_rpi_02_ssh_wifi.jpg) |
| Jetson 환경 (IP 가림) | Pi 네트워크 (IP 가림) | Pi SSH·Wi-Fi |

| 16_k8s_01_worker_to_jetson.png | 16_jetson_03_model_file.png | 16_jetson_01_jihyun_ok.png |
| --- | --- | --- |
| ![](img/16_k8s_01_worker_to_jetson.png) | ![](img/16_jetson_03_model_file.png) | ![](img/16_jetson_01_jihyun_ok.png) |
| Worker 주소 (IP 가림) | Jetson 모델 파일 | 권지현 OK |

| 16_jetson_02_seongseop_ok.png | 16_jetson_04_doeun_ok_ng.png | 16_jetson_05_dongyun_ok_ng.png |
| --- | --- | --- |
| ![](img/16_jetson_02_seongseop_ok.png) | ![](img/16_jetson_04_doeun_ok_ng.png) | ![](img/16_jetson_05_dongyun_ok_ng.png) |
| 김성섭 OK | 김도은 NG | 이동윤 OK·NG |

**12/31 카메라 통합 검증 (배추 이미지는 가리고 AI 검출 박스·라벨만 표시, IP 가림)**

| 16_camera_01_roi_galaxy.png | 16_camera_02_shoot_ps.png | 16_camera_07_ng_meta_json.png |
| --- | --- | --- |
| ![](img/16_camera_01_roi_galaxy.png) | ![](img/16_camera_02_shoot_ps.png) | ![](img/16_camera_07_ng_meta_json.png) |
| Galaxy Viewer ROI 값 | 촬영 서버 `사진 준비 완료` | 이물 검사 화면 + 촬영 `meta.json` |

| 16_camera_03_ok_screen_pi.png | 16_camera_04_ng_screen_pi.png | 16_camera_08_ai_down_pi.png |
| --- | --- | --- |
| ![](img/16_camera_03_ok_screen_pi.png) | ![](img/16_camera_04_ng_screen_pi.png) | ![](img/16_camera_08_ai_down_pi.png) |
| 정상: 화면 OK · Pi 초록 | 이물: 화면 NG · Pi 빨강 | AI 통신 실패: Pi 오류 |

| 16_camera_05_db.png | 16_camera_06_worker_log.png | 16_camera_09_shoot_fail.png |
| --- | --- | --- |
| ![](img/16_camera_05_db.png) | ![](img/16_camera_06_worker_log.png) | ![](img/16_camera_09_shoot_fail.png) |
| DB 검사·결과·검출 | Worker 로그 (같은 검사 ID) | 촬영 실패: 화면 문구, Pi 직전 결과 유지 |

**12/31 16-4 Lakehouse → 대시보드**

| 16_gold_00_sample_serve.png | 16_gold_01_worker_log.png | 16_gold_02_dashboard.png |
| --- | --- | --- |
| ![](img/16_gold_00_sample_serve.png) | ![](img/16_gold_01_worker_log.png) | ![](img/16_gold_02_dashboard.png) |
| 촬영 서버 샘플 모드로 버튼 검사 3건 | Worker `lakehouse_refreshed` (Gold 128, PASS) | 대시보드 "Gold 기준 · 결과 129건", 오늘 15 |
