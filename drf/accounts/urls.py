"""
accounts 앱 주소 — config/urls.py에서 path("api/accounts/", include("accounts.urls"))로 연결
"""
from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import LoginTokenView

app_name = "accounts"

urlpatterns = [
    path("token/", LoginTokenView.as_view(), name="token"),                  # 토큰 발급
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),  # 토큰 재발급
]
