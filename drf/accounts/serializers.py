"""
accounts 앱 — JWT 토큰 발급용 Serializer
세션 로그인(kimchi login_view)과 응답을 똑같이 맞춘다 (12/8 결정)
  성공: {access, refresh, username, is_director}
  실패: 401 LOGIN_FAILED (아이디 없음·비밀번호 틀림을 나누지 않음)
is_director는 응답 본문에만 넣고 토큰 안(claim)에는 넣지 않는다 (12/7 결정)
"""
from rest_framework import exceptions
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from ai_gateway.services import ApiError


class LoginTokenSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        try:
            data = super().validate(attrs)  # 아이디·비밀번호 확인 후 access·refresh 발급
        except exceptions.AuthenticationFailed:
            raise ApiError(401, "LOGIN_FAILED", "아이디 또는 비밀번호가 틀렸습니다")

        data["username"] = self.user.username
        data["is_director"] = self.user.is_director
        return data
