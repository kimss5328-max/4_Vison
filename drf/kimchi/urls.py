"""
kimchi 앱 주소 — 08 API 2절 (path 9개, ImageView는 path 1개로 GET·POST 처리)
config/urls.py에서 path("", include("kimchi.urls"))로 연결되어 있다.
"""

from django.conf import settings
from django.urls import path, re_path
from django.views.generic import RedirectView   # 첫 주소 → 사용자 페이지 (12/15)
from django.views.static import serve
from .metrics import metrics_view
from .pipeline_metrics import pipeline_metrics
from . import views

app_name = "kimchi"

urlpatterns = [
    path("", RedirectView.as_view(url="/inspector/")),      # 첫 주소 → 사용자 페이지 (12/15)
    # 상태 확인 — 감시 도구용, 로그인 없음 (12/17 TODO ①, 12-2 1절)
    path("health/", views.health, name="health"),
    # 사용자 페이지
    path("inspector/", views.inspector, name="inspector"),                  # 1 GET  HTML
    path("inspector/images/", views.ImageView.as_view(), name="images"),    # 2 POST 업로드 / 3 GET 목록
    path("inspector/inspect/", views.inspect, name="inspect"),              # 4 POST 추론 접수 (202)
    path("inspector/inspect/<uuid:job_id>/", views.inspect_status,
         name="inspect_status"),                                            # 4-2 GET 상태 조회 (12/16)
    # 계정
    path("accounts/signup/", views.signup, name="signup"),                  # 5 POST
    path("accounts/login/", views.login_view, name="login"),                # 6 POST
    path("accounts/logout/", views.logout_view, name="logout"),             # 7 POST
    # 관리자 페이지
    path("dashboard/", views.dashboard, name="dashboard"),                  # 8 GET  HTML
    path("dashboard/stats/", views.dashboard_stats, name="dashboard_stats"),  # 9 GET  통계

    # Raspberry Pi 신호등 — 로그인 대신 조회 전용 토큰 (12/30)
    path("api/jobs/", views.recent_jobs, name="recent_jobs"),               # GET 최근 검사 결과

    # Prometheus 수집 주소 — 끝에 / 없음, monitoring/prometheus.yml과 같아야 한다 (12/21)
    path("metrics", metrics_view, name="metrics"),                          # job="django"
    path("pipeline-metrics", pipeline_metrics, name="pipeline_metrics"),    # job="pipeline"
]

# 개발 서버(DEBUG=True)에서만 업로드 이미지 /media/... 주소를 연다
if settings.DEBUG:
    urlpatterns += [
        re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
    ]
