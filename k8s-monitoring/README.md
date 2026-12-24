# k8s-monitoring — 13회차 Kubernetes 배포 설정

클러스터 `kimchi-k8s` / Namespace `kimchi`.
교안의 `ai-monitoring-k8s` / `ai-lab` 을 우리 이름으로 바꿨다.
`docker-compose.yml` 과 `.env.example`(12/23 기준)을 그대로 옮긴 것이다.

## compose → Kubernetes 대응

| compose | Kubernetes |
|---|---|
| `env_file: .env` | Secret `kimchi-secret` (`--from-env-file=.env`) |
| `environment: {...}` | ConfigMap `kimchi-config` (Secret 뒤에 두어 덮어씀) |
| `./drf/media`, `./drf/lake` | PVC `kimchi-media`, `kimchi-lake` |
| `kimchi_postgres_data` 등 named volume | PVC `kimchi-pgdata`, `kimchi-prometheus`, `kimchi-grafana` |
| `tmpfs: /tmp/prometheus_multiproc` | `emptyDir: {medium: Memory}` |
| `${KIMCHI_MODEL_DIR}:/models:ro` | `hostPath: /data/kimchi-model` (읽기 전용) |
| `pull_policy: never` | `imagePullPolicy: IfNotPresent` |
| `depends_on: condition: service_healthy` | `readinessProbe` + 배포 순서 |
| `healthcheck` | `readinessProbe` |
| `docker compose run --rm django ... migrate` | Job `kimchi-migrate` (06) |

## 파일

| 번호 | 파일 | 내용 |
|---|---|---|
| 00 | `00-namespace.yaml` | Namespace `kimchi` |
| 01 | `01-config.yaml` | ConfigMap (컨테이너용 주소) |
| 02 | `02-pvc.yaml` | media·lake·pgdata·prometheus·grafana |
| 03 | `03-postgres.yaml` | DB |
| 04 | `04-redis.yaml` | 브로커 |
| 05 | `05-ai.yaml` | FastAPI (AI 추론) |
| 06 | `06-migrate-job.yaml` | DB 표 만들기 (한 번만) |
| 07 | `07-django.yaml` | Django |
| 08 | `08-worker.yaml` | Celery Worker |
| 09 | `09-prometheus.yaml` | 지표 수집 (Pod 별 발견) |
| 10 | `10-grafana.yaml` | 대시보드 |
| 11 | `11-hpa.yaml` | AI 자동 확장 (K8S-F 끝난 뒤) |

## 배포

```bash
cd ~/kimchi_drf
minikube profile kimchi-k8s
k() { minikube -p kimchi-k8s kubectl -- --context=kimchi-k8s "$@"; }

# 0) 모델을 노드에 복사 (NDA: 이미지에 넣지 않음)
#    .env 의 KIMCHI_MODEL_DIR·KIMCHI_MODEL_FILE 을 확인하고 그 파일을 복사한다
minikube -p kimchi-k8s ssh -- sudo mkdir -p /data/kimchi-model
minikube -p kimchi-k8s cp ./model/subject8_kimchi_detection/models/baseline/kimchi_yolo_v4_1s.pt \
  /data/kimchi-model/kimchi_yolo_v4_1s.pt
minikube -p kimchi-k8s ssh -- ls -l /data/kimchi-model

# 1) Namespace
k apply -f k8s-monitoring/00-namespace.yaml

# 2) Secret (.env 전체 — YAML 에 비밀번호를 쓰지 않는다)
k -n kimchi create secret generic kimchi-secret --from-env-file=.env
k -n kimchi get secret kimchi-secret -o jsonpath='{.data}' | tr ',' '\n' | cut -d'"' -f2

# 3) 설정과 저장 공간
k apply -f k8s-monitoring/01-config.yaml
k apply -f k8s-monitoring/02-pvc.yaml
k -n kimchi get pvc

# 4) DB·Redis 먼저
k apply -f k8s-monitoring/03-postgres.yaml
k apply -f k8s-monitoring/04-redis.yaml
k -n kimchi rollout status deploy/db --timeout=300s
k -n kimchi rollout status deploy/redis --timeout=300s

# 5) DB 표 만들기
k apply -f k8s-monitoring/06-migrate-job.yaml
k -n kimchi wait --for=condition=complete job/kimchi-migrate --timeout=300s
k -n kimchi logs job/kimchi-migrate

# 6) AI·Django·Worker
k apply -f k8s-monitoring/05-ai.yaml
k -n kimchi rollout status deploy/fastapi --timeout=600s     # 모델 로딩 포함
k apply -f k8s-monitoring/07-django.yaml
k apply -f k8s-monitoring/08-worker.yaml
k -n kimchi rollout status deploy/django --timeout=300s
k -n kimchi rollout status deploy/worker --timeout=300s

# 7) 모니터링
k apply -f k8s-monitoring/09-prometheus.yaml
k -n kimchi create configmap kimchi-dashboard \
  --from-file=kimchi-dashboard.json=monitoring/grafana/kimchi-dashboard.json
k apply -f k8s-monitoring/10-grafana.yaml

# 8) 확인
k -n kimchi get pods
k -n kimchi get deploy
k -n kimchi get pvc
```

## 접속 (터미널을 하나씩)

```bash
k -n kimchi port-forward svc/django     18000:8000    # http://localhost:18000
k -n kimchi port-forward svc/fastapi    18001:8001    # http://localhost:18001/docs
k -n kimchi port-forward svc/prometheus 19090:9090    # http://localhost:19090/targets
k -n kimchi port-forward svc/grafana    13000:3000    # http://localhost:13000
```

## 배포 직후 반드시 확인할 것

```bash
# 7개 Pod 가 Running / READY 1/1
k -n kimchi get pods

# AI 가 더미가 아닌지 — 가장 중요
curl -fsS http://localhost:18001/health       # "mode":"yolo" 여야 한다

# 수집 대상 (K05)
#   http://localhost:19090/targets
#   django · pipeline · worker · fastapi · prometheus 가 UP

# 검사 1건 뒤 단계별 지표
#   http://localhost:19090  →  kimchi_stage_duration_seconds_count
#   job="worker" 로 queue_wait·ai_http·inference·save·total 다섯 줄
```

검사 1건은 호스트에서 돌린다. `KIMCHI_BASE_URL` 을 포트포워딩 주소로 바꾼다.

```bash
source drf/.venv/bin/activate
export KIMCHI_TEST_USER=user
read -s -p "비밀번호: " KIMCHI_TEST_PASSWORD && echo && export KIMCHI_TEST_PASSWORD
export KIMCHI_BASE_URL=http://127.0.0.1:18000
export KIMCHI_AI_URL=http://127.0.0.1:18001
python scripts/smoke_test.py normal "/mnt/c/Users/user1/Documents/비교사진들"
```

## 실험 (10단락)

```bash
# K8S-E — AI Pod 삭제 후 자동 복구
k -n kimchi get pods -w                       # 다른 터미널에서 지켜보기
k -n kimchi delete pod -l app=fastapi

# K8S-F — 수동 확장
k -n kimchi scale deploy/worker  --replicas=2
k -n kimchi scale deploy/fastapi --replicas=2
k -n kimchi scale deploy/worker  --replicas=1
k -n kimchi scale deploy/fastapi --replicas=1
k top pods -n kimchi
```

## 종료

```bash
minikube stop -p kimchi-k8s
```

`minikube delete` 는 쓰지 않는다. PVC 와 배포 설정이 사라진다.

## 자신의 .env 와 맞출 것

- `KIMCHI_MODEL_FILE` — `.env.example` 에는 `kimchi_v4_1_best.pt` 로 적혀 있으나
  12/23 실제 컨테이너에 있던 파일은 `kimchi_yolo_v4_1s.pt` 였다.
  `05-ai.yaml` 의 `KIMCHI_MODEL_PATH` 와 노드에 복사할 파일 이름을 자신의 `.env` 에 맞춘다.
- `KIMCHI_MODEL_DIR` — 모델 파일이 실제로 있는 폴더
- `DEBUG=True` 여야 한다 (False 면 ALLOWED_HOSTS 가 비어 모든 요청이 400)
- Django `/health/` 가 있는지 (`drf/kimchi/health.py`, 12/17 작성)
