from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .services import ApiError, check_health, request_predict


class AIHealthView(APIView):
    """GET /api/ai/health/ — AI 서버 연결 확인"""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(check_health())


class AIPredictView(APIView):
    """POST /api/ai/predict/ — 이미지 1장을 AI 서버로 보내 추론 결과를 받음"""

    permission_classes = [IsAuthenticated]

    parser_classes = [MultiPartParser]

    def post(self, request):
        image = request.FILES.get("file")
        if image is None:
            raise ApiError(400, "FILE_REQUIRED", "form-data의 file 필드에 이미지를 넣어 주세요")
        return Response(request_predict(image))
