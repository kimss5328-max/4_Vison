"""
accounts 앱 — JWT 토큰 발급 View
POST /api/accounts/token/ : 아이디·비밀번호 → access·refresh + username·is_director
"""
from rest_framework_simplejwt.views import TokenObtainPairView

from .serializers import LoginTokenSerializer


class LoginTokenView(TokenObtainPairView):
    serializer_class = LoginTokenSerializer
