from django.urls import path

from . import views

app_name = "ai_gateway"

urlpatterns = [
    path("health/", views.AIHealthView.as_view(), name="health"),
    path("predict/", views.AIPredictView.as_view(), name="predict"),
]
