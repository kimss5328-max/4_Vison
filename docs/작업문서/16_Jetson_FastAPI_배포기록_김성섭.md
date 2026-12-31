# 16회차 Jetson FastAPI 배포 기록

김치 이물 검사 · 4조 · 작성 김성섭 · 2026-12-30 · 브랜치 `feature/PM`

- 팀 프로젝트의 FastAPI(`ai_service`, ONNX Runtime 방식)를 Jetson에 배포하고, 내 PC Kubernetes의 Worker가 Jetson을 호출하도록 연결했다.
- **같은 사진에서 내 PC와 Jetson의 검출 결과가 일치했다** (이물 사진 6개 검출, 정상 시료 0개 검출).
- Jetson의 추론 시간은 내 PC의 약 5배다 (710~770ms, PC는 141~151ms). CPU 기준이며 GPU·TensorRT는 미검증이다.
- 판정 표기: **PASS** / **미확인**(했지만 증거를 아직 남기지 않음) / **미실시**
- 장비 IP와 계정 비밀번호는 이 문서에 적지 않는다. 주소는 `<JETSON_IP>`로 표기한다.

## 0. 진행 상황

| 교안 | 내용 | 판정 |
|---|---|---|
| STEP 2~5 | 강사 시연 (로켓, 우주비행사) | 미실시 (팀 프로젝트로 바로 진행) |
| STEP 6-3 ③⑤⑥ | ONNX 변환, 기존 모델과 비교, 추론 코드 수정 | PASS (12/28 완료분 사용) |
| STEP 6-3 ⑦ | Jetson으로 파일 복사, ARM64 이미지 빌드 | PASS |
| STEP 6-3 ⑧ | Jetson FastAPI 실행, 단독 추론 | PASS |
| STEP 6-3 ⑨ | Worker의 AI 주소를 Jetson으로 변경 | PASS |
| STEP 6-3 ⑩ | 기존 검사 흐름으로 통합 시험 | PASS (`smoke_test.py` 사용, 화면 버튼은 미실시) |
| STEP 6-4 | 같은 검사 ID를 Worker·Jetson·DB에서 확인 | PASS (2-6 참고) |
| STEP 7 | Kubernetes 환경에서 Jetson 연동 | PASS (처음부터 Kubernetes의 Worker로 연결함) |
| STEP 7-7 | Prometheus·Grafana 확인, Jetson 지표 수집 | 미실시 |

## 1. 장비 구성과 배포 계획

### 1-1. 변경 전후 연결도

```mermaid
flowchart LR
    subgraph PC["내 PC · minikube (kimchi-k8s)"]
        U["검사 요청"] --> D["Django"]
        D --> W["Worker"]
        F1["FastAPI (kimchi-ai:onnx)"]
        DB[("PostgreSQL")]
        W --> DB
    end
    subgraph J["Jetson · Docker"]
        F2["FastAPI (team-edge-ai:onnx)<br/>+ kimchi_yolo_v4_1s.onnx"]
    end
    W -. "변경 전: http://fastapi:8001" .-> F1
    W == "변경 후: http://JETSON_IP:8001" ==> F2
```

- Django, Worker, Redis, PostgreSQL은 내 PC에 그대로 둔다. 추론 서버만 Jetson으로 옮겼다.
- 클러스터 안의 FastAPI는 지우지 않았다. Worker의 주소만 바꿨으므로 한 줄로 되돌릴 수 있다.

### 1-2. 장비 환경

| 항목 | 값 | 비고 |
|---|---|---|
| CPU 아키텍처 | `aarch64` | `uname -m` |
| Jetson Linux 버전 | R36.4.4 | `R36 (release), REVISION: 4.4`, `EABI: aarch64` |
| Jetson 모델명 | **미확인** | 출력에는 `BOARD: generic`으로만 나옴. 교안 기준은 Orin Nano Super |
| 디스크 | 전체 28GB, 빌드 전 여유 2.7GB (90%) | |
| 빌드 후 여유 | 2.3GB (92%) | 이미지 389MB |
| 계정 | `team` (팀 공용) | 모델과 서버는 김성섭 담당 |

### 1-3. 모델과 배포 방식

| 항목 | 값 |
|---|---|
| 모델 키 | `kimchi_yolo_v4_1s` |
| 배포 형식 | ONNX (`kimchi_yolo_v4_1s.onnx`, 11MB) |
| 추론 라이브러리 | ONNX Runtime, CPU |
| 원본 가중치 (`.pt`) | 내 PC에만 보관. Jetson, Git, Docker 이미지에 없음 |

**ONNX를 선택한 이유:** Jetson의 디스크 여유가 2.7GB뿐이다. 내 PC 기준으로 PyTorch 이미지는 풀린 크기가 2.57GB, ONNX 이미지는 650MB다. PyTorch 방식은 올리기 어렵고 ONNX 방식은 여유 있게 올라간다.

| 이미지 | 압축 크기 | 풀린 크기 |
|---|---|---|
| `kimchi-ai:k8s-monitoring` (PyTorch, AMD64) | 584MB | 2.57GB |
| `kimchi-ai:onnx` (ONNX, AMD64) | 166MB | 650MB |
| `team-edge-ai:onnx` (ONNX, ARM64, Jetson) | 측정 안 함 | 389MB |

### 1-4. 모델 취급

- 이미지에는 코드만 들어 있고, 모델은 실행할 때 `models/` 폴더를 연결해서 읽는다.
- 모델 파일이 없으면 서버는 더미 모드로 뜬다. Jetson에서 처음 실행했을 때 `model_load_failed mode=dummy ... File doesn't exist`로 확인했다.
- EC2(14회차)는 지금도 모델 없이 더미 모드다.

## 2. Jetson AI 추론

### 2-1. Jetson으로 보낸 파일

교안의 예시(`ai/`, `inference.py`, `best.onnx`)와 우리 프로젝트의 이름이 달라 아래처럼 바꿨다.

| Jetson 위치 | 내 PC의 원본 | 교안 예시 |
|---|---|---|
| `~/edge16-team/app/` 코드 6개 | `ai_service/{Dockerfile,requirements.txt,main.py,detector.py,metrics.py,.dockerignore}` | `ai/...`, `inference.py` |
| `~/edge16-team/probe.py` | `ci/probe.py` | 같음 |
| `~/edge16-team/ai.env` | `ci/ai.env.example` | 같음 |
| `~/edge16-team/models/kimchi_yolo_v4_1s.onnx` | `~/kimchi-model/kimchi_yolo_v4_1s.onnx` (저장소 밖) | `models/best.onnx` |

- 강사 시연용 폴더(`~/edge16/`)와 섞이지 않도록 교안 STEP 6의 팀 폴더(`~/edge16-team/`)를 썼다.
- `export_onnx.py`, `compare_onnx.py`는 내 PC에서 쓰는 도구라 보내지 않았다.
- 기존 `.env`(DB 접속 정보)는 보내지 않았다.

```bash
# 내 PC (WSL). J="team@<JETSON_IP>"
ssh "$J" 'mkdir -p ~/edge16-team/{app,models}'
cd ~/4_Vison
scp ai_service/{Dockerfile,requirements.txt,main.py,detector.py,metrics.py,.dockerignore} "$J:edge16-team/app/"
scp ci/probe.py "$J:edge16-team/"
scp ci/ai.env.example "$J:edge16-team/ai.env"
scp ~/kimchi-model/kimchi_yolo_v4_1s.onnx "$J:edge16-team/models/"
```

### 2-2. 빌드와 실행

```bash
# Jetson
cd ~/edge16-team
sudo docker build -t team-edge-ai:onnx ./app
JIP=$(hostname -I | awk '{print $1}')
sudo docker run -d --name team-edge-ai -p "$JIP:8001:8001" \
  --env-file ./ai.env -v "$PWD/models:/models:ro" team-edge-ai:onnx
```

| 항목 | 값 |
|---|---|
| 이미지 | `team-edge-ai:onnx`, `arm64` |
| 이미지 ID | `sha256:d923f331aca12ca5f5c283cb2d3b4fb311429724fadc41a707d19cf5346cb223` |
| 컨테이너 | `team-edge-ai`, `Up`, `<JETSON_IP>:8001->8001` |
| 모델 경로 설정 | `KIMCHI_MODEL_PATH=/models/kimchi_yolo_v4_1s.onnx` (`ai.env`) |
| `/health` | `{"status":"ok","model_key":"kimchi_yolo_v4_1s","mode":"yolo","device":"CPU"}` |
| 실행 중인 이미지 ID가 빌드한 ID와 같은지 | **일치.** 빌드와 실행 모두 `sha256:d923f331...cb223`, 상태 `running` |

- 기존 Dockerfile과 `requirements.txt`를 수정하지 않고 ARM64에서 그대로 빌드됐다.
- EC2용으로 만든 `ai.env`를 그대로 썼다. 교안 예시의 `MODEL_PATH` 대신 우리 설정 이름(`KIMCHI_MODEL_PATH`)을 쓴다.

### 2-3. 배포 전 기준선: 내 PC Kubernetes를 ONNX 버전으로 교체

Jetson에 올리기 전에, 같은 코드를 내 PC의 Kubernetes에서 실제 모델로 먼저 검증했다.

```bash
docker build -t kimchi-ai:onnx ai_service
minikube -p kimchi-k8s image load kimchi-ai:onnx
minikube -p kimchi-k8s cp ~/kimchi-model/kimchi_yolo_v4_1s.onnx /data/kimchi-model/kimchi_yolo_v4_1s.onnx
k -n kimchi set env deployment/fastapi KIMCHI_MODEL_PATH=/models/kimchi_yolo_v4_1s.onnx
k -n kimchi set image deployment/fastapi '*=kimchi-ai:onnx'
```

| 항목 | 결과 |
|---|---|
| 새 Pod | `fastapi-8bbf7c49-nbgpn`, `1/1 Running`, 재시작 0 |
| 모델 불러오기 | `model_ready load_ms=422` |
| Pod 준비까지 | 약 8초 (PyTorch 버전은 1~2분) |
| `/health`, 지표 | `mode: yolo`, `kimchi_ai_model_loaded 1.0` |

**주의:** 이 변경은 실행 중인 클러스터에만 적용했다. `k8s-monitoring/05-fastapi.yaml`과 `01-config.yaml`은 아직 PyTorch 기준이다.

### 2-4. Worker를 Jetson에 연결

```bash
JIP=$(cut -d@ -f2 ~/edge16-jetson-host)
k -n kimchi set env deployment/worker AI_SERVICE_URL="http://$JIP:8001"
k -n kimchi rollout status deployment/worker --timeout=300s
```

### 2-5. 정상·이물 시험 결과

| 시험 | 입력 | 내 PC Kubernetes (기존) | Jetson | 통합 흐름 판정 | 일치 |
|---|---|---|---|---|---|
| T01 정상 | `...CYII.png` (1250×710) | 검출 0개, 150.5ms | 검출 0개, 710.5ms | OK, 검출 0개 (1,069.9ms) | 일치 |
| T02 이물 | `비교사진들` 폴더의 첫 사진 (2,993,520바이트) | 검출 6개, NG, 140.8ms | 검출 6개, NG, 769.9ms | NG, 검출 6개 (2,083.9ms) | 일치 |

- T01의 두 서버 값은 같은 사진을 `/predict`에 직접 보낸 결과다 (`x-job-id: cmp-ok-1`).
- T01 통합 흐름의 검사 ID는 `scripts/results/20261230_113845_smoke_normal.json`에 있다. **미기재.**
- **T01의 정상 시료는 실제 촬영 사진이 아닐 가능성이 있다.** 파일 이름이 웹에서 생성한 이미지의 형태다. 확인 필요.
- **T02 사진이 실제 이물 사진인지(기대값 NG)는 확인 필요.** 이 모델은 깨끗한 배추의 줄기와 잎맥을 이물로 잡는 경향이 있다 (12/22 확인).
- 그래서 이 표가 증명하는 것은 **"두 장비가 같은 결과를 낸다"** 이고, "판정이 정답이다"는 아니다.

### 2-6. 대표 검사 증빙 (T02)

| 위치 | 검사 ID | 증거 |
|---|---|---|
| 내 PC Kubernetes FastAPI (11:23, 연결 전) | `2d103434-5e75-4a10-9c4a-a49ffd63ae84` | `predict_end detections=6 inference_ms=140.8 duration_ms=202.2 status=200` |
| Jetson FastAPI (11:35, 연결 후) | `5acfcb3a-4b37-41a4-99ba-ead355895f61` | `predict_received bytes=2993520` → `predict_start lock_wait_ms=0.0` → `predict_end detections=6 inference_ms=769.9 duration_ms=1004.8 status=200` |
| Worker 호출 주소 | | `http://<JETSON_IP>:8001` |
| Worker 로그 (같은 ID) | `5acfcb3a-...` | `task_start queue_wait_ms=22.0` → `ai_done ai_http_ms=1506.0 inference_ms=769.9` → `task_success total_ms=1532.5 decision=NG detections=6` (Pod `worker-58ff7bf994-wbvcs`) |
| PostgreSQL (같은 ID) | `5acfcb3a-...` | `kimchi.InspectionJob`, `status=SUCCESS`, `image_id=155`, `durations_ms`의 `ai_http=1506.0`, `total=1530.4` |
| 내부 FastAPI가 이 검사를 처리하지 않음 | `5acfcb3a-...` | 해당 ID의 로그 0건 |

**한 건의 검사 ID가 Worker, Jetson, DB 세 곳에 모두 남았다.** 검출 개수(6), 판정(NG), 추론 시간(769.9ms)도 세 곳에서 같다.

확인에 쓴 명령:

```bash
JOB=5acfcb3a-4b37-41a4-99ba-ead355895f61
k -n kimchi exec deployment/worker -- printenv AI_SERVICE_URL
k -n kimchi logs deployment/worker --since=90m | grep -F "$JOB"
k -n kimchi logs deployment/fastapi --since=90m | grep -c "$JOB"   # 0
# Jetson
sudo docker logs team-edge-ai 2>&1 | grep -E "model_ready|$JOB"
```

**두 장비의 시계가 맞지 않는다.** Jetson 로그의 수신 시각(11:35:10.384)이 Worker의 작업 시작 시각(11:35:12.220)보다 약 2초 빠르다. 같은 검사인지는 시각이 아니라 검사 ID로 판단해야 한다.

## 3. 성능과 한계

| 측정 항목 | 조건 | 내 PC Kubernetes | Jetson |
|---|---|---|---|
| 모델 불러오기 | 서버 시작 시 1회 | 422ms | 1,471ms |
| 추론 시간 (T02) | `inference_ms`, 1회 | 140.8ms | 769.9ms |
| 추론 시간 (T01) | `inference_ms`, 1회 | 150.5ms | 710.5ms |
| FastAPI 처리 전체 (T02) | `duration_ms`, 1회 | 202.2ms | 1,004.8ms |
| Worker의 AI 호출 시간 (T02) | `ai_http_ms`, 사진 전송 포함, 1회 | 측정값 없음 | 1,506.0ms |
| Worker 작업 전체 (T02) | `total_ms`, 1회 | 측정값 없음 | 1,532.5ms |
| 검사 전체 시간 (T02) | `smoke_test` 접수부터 완료 확인까지 | 1,074.8ms | 2,083.9ms |
| 실행 환경 | | AMD64, CPU, ONNX | ARM64, CPU, ONNX |

**한계**

- **모든 값이 1회 측정이다.** Jetson의 769.9ms는 서버를 켠 뒤 첫 요청이라 평소보다 느릴 수 있다. 반복 측정이 필요하다.
- **검사 전체 시간은 조회 간격의 영향을 받는다.** `smoke_test.py`가 1초 간격으로 결과를 조회하므로 약 1.07초 단위로 나온다. 장비 간 비교는 `inference_ms`로 해야 한다.
- **네트워크 전송에 약 0.5초가 든다.** Worker가 잰 호출 시간(1,506.0ms)에서 Jetson의 처리 시간(1,004.8ms)을 빼면 약 500ms가 남는다. 약 3MB인 사진을 내 PC에서 Jetson으로 보내고 응답을 받는 시간으로 보인다. 1회 측정이라 추정이다.
- **Jetson 내부에서도 추론 외 시간이 235ms 든다.** 처리 전체(1,004.8ms)에서 추론(769.9ms)을 뺀 값으로, 사진을 받아 읽고 전처리하는 시간이다.
- **GPU, TensorRT는 미검증이다.** CPU 기준선만 측정했다.
- **FPS, 카메라 촬영, Raspberry Pi 표시 지연은 미측정이다.**
- **추론은 한 번에 한 건씩 처리한다.** 팀원이 동시에 쓰면 대기 시간(`lock_wait_ms`)이 생긴다.
- **Jetson 지표는 Grafana에 나오지 않는다.** Prometheus가 클러스터 내부 FastAPI만 수집한다. Jetson을 수집 대상에 추가하는 작업은 하지 않았다.

## 4. 문제 해결 기록

| 증상 | 원인 | 조치 |
|---|---|---|
| `scp: stat local "ai/Dockerfile": No such file or directory` | 교안 명령은 강사 프로젝트(`ai/`) 기준인데 `~/4_Vison`에서 실행함. 우리 폴더는 `ai_service/` | 폴더와 파일 이름을 우리 것으로 바꿈 (`inference.py` → `detector.py`) |
| 비밀번호를 묻지 않음 | `echo`를 붙인 미리보기 명령을 실행했거나 `$J`가 비어 있었음 | `J`를 `~/edge16-jetson-host`에 저장해 새 창에서도 불러오게 함 |
| 우리 파일을 `edge16/ai/`로 보낼 뻔함 | 교안 STEP 2~5(강사 시연)와 STEP 6(팀 프로젝트)의 폴더를 구분하지 않음 | 팀 프로젝트는 `~/edge16-team/`으로 분리 |
| `FileNotFoundError: '김치사진폴더경로'` | 예시 문구를 그대로 입력함 | 실제 사진 폴더 경로로 지정 |
| Jetson에서 `ssh: Could not resolve hostname` | 이미 Jetson 안에서 접속 명령을 실행함 | `hostname; uname -m`으로 현재 위치 확인 |
| Jetson 첫 실행이 `mode: dummy` | 모델 파일을 아직 보내지 않음 (의도한 상태) | `.onnx` 전송 후 `docker restart`. 이미지 재빌드 없이 `mode: yolo`로 전환 |

## 5. 남은 일

1. **증거 보완:** 웹 화면(`http://127.0.0.1:18000`)에서 두 검사의 OK/NG 결과 캡처, T01 통합 흐름의 검사 ID 기록, Jetson 모델명 확인.
2. **반복 측정:** 같은 사진으로 3회 이상 실행해 Jetson의 평소 추론 시간을 구한다.
3. **실제 촬영한 정상 사진으로 T01 재시험**, T02 사진의 기대값 확인.
4. **YAML 반영:** 클러스터에만 적용한 ONNX 설정을 `k8s-monitoring/` 파일에 반영할지 팀과 정한다.
5. **팀 공유:** Jetson 서버 주소, 컨테이너 이름(`team-edge-ai`), 포트(8001), 폴더(`~/edge16-team/`).
6. **11번 보고서 반영:** 1절(장비 구성), 2절(Jetson AI 추론), 5절(성능과 한계).
7. **다음 수업:** Raspberry Pi 연동. Worker가 Jetson에 연결된 상태를 전제로 한다.

### 운영 명령

```bash
# Jetson을 껐다 켠 뒤 서버 다시 시작
sudo docker start team-edge-ai
# 재부팅 때 자동으로 올라오게 하기
sudo docker update --restart unless-stopped team-edge-ai

# Worker를 내부 FastAPI로 되돌리기 (내 PC)
k -n kimchi set env deployment/worker AI_SERVICE_URL-
k -n kimchi rollout status deployment/worker --timeout=300s
k -n kimchi exec deployment/worker -- printenv AI_SERVICE_URL   # http://fastapi:8001

# 클러스터의 FastAPI를 PyTorch 버전으로 되돌리기 (내 PC)
k -n kimchi set image deployment/fastapi '*=kimchi-ai:k8s-monitoring'
k -n kimchi set env deployment/fastapi KIMCHI_MODEL_PATH-

# Jetson에서 모델 지우기 (필요할 때)
rm -f ~/edge16-team/models/*.onnx && sudo docker restart team-edge-ai
```

### 제출·공유 시 주의

- Jetson IP, 계정 비밀번호, SSH 키는 문서와 캡처에 넣지 않는다.
- 모델 파일(`.pt`, `.onnx`)과 `scripts/results/`의 결과 JSON은 Git에 올리지 않는다.
- 캡처에 김치 사진이 보이지 않게 한다.
