"""AI 서버 Prometheus 지표 (12/21, 12-5 STEP 5, 모니터링 약속 초안 5절)

Prometheus(job="fastapi")가 fastapi:8001/metrics로 5초마다 가져간다 (main.py의 /metrics).
로그(predict_start·predict_end 등)와 같은 자리에서 같은 값을 숫자로 모은다.
로그는 한 건 추적용, 지표는 여러 건 요약용.

| 지표 | 종류 | 약속 | 기록 위치 (로그) |
|---|---|---|---|
| kimchi_ai_stage_duration_seconds{stage="lock_wait"} | Histogram | M06 AI 줄 대기 | predict_start (lock_wait_ms) |
| kimchi_ai_requests_total{status="200"/"400"/"500"} | Counter | M07 AI 요청 결과 | predict_end·predict_dummy / predict_rejected / predict_error |
| kimchi_ai_model_loaded | Gauge | (추가 제안) P6 보조 | 서버 시작 때 1 = yolo, 0 = 더미 |

- 규칙(약속 3절): 앞말 kimchi_, 건수는 _total, 시간은 초(_seconds), 구간·결과는 라벨로, buckets는 수업과 같게
- 추론 시간(inference)·AI 왕복(ai_http)은 worker가 기록한다(stage="inference"·"ai_http"). 여기서는 다시 세지 않는다
- 서버가 꺼졌는지는 Prometheus가 자동으로 만드는 up{job="fastapi"}로 본다
- 더미 결과도 200이라 status만으로는 구분이 안 된다 → kimchi_ai_model_loaded로 본다 (08 #14)
- uvicorn 프로세스 1개 기준 (프로세스를 여러 개로 띄우면 multiprocess 설정이 따로 필요)
"""

from prometheus_client import Counter, Gauge, Histogram

# 약속 3절: 수업과 같은 구간(초)
BUCKETS = (.005, .01, .05, .1, .25, .5, 1, 2, 5, 10, 30, 60, 120, 300, 600)

# M06 AI 줄 대기 — 한 번에 한 장만 추론(lock)하므로 몰리면 여기서 기다린다
STAGE = Histogram(
    "kimchi_ai_stage_duration_seconds",
    "AI server stage duration",
    ["stage"],
    buckets=BUCKETS,
)

# M07 AI 요청 결과 — 라이브러리가 끝에 _total을 붙인다 → kimchi_ai_requests_total
REQUESTS = Counter(
    "kimchi_ai_requests",
    "AI predict requests by HTTP status",
    ["status"],
)

# 모델 상태 — 더미 모드인데 정상처럼 보이는 문제를 그래프에서 바로 보이게
MODEL_LOADED = Gauge(
    "kimchi_ai_model_loaded",
    "1 if the YOLO model is loaded, 0 if dummy mode",
)

# 한 번도 안 생긴 값도 0으로 보이게 미리 만든다 (Grafana에서 'No data' 대신 0)
STAGE.labels("lock_wait")
for _status in ("200", "400", "500"):
    REQUESTS.labels(_status)
