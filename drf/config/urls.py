from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/ai/", include("ai_gateway.urls")),
    path("api/accounts/", include("accounts.urls")),
    path("", include("kimchi.urls")),
]
