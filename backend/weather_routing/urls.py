from django.urls import path, include
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)


def _health(request):
    from django.http import JsonResponse
    return JsonResponse({"ok": True})


urlpatterns = [
    path("api/health", _health),
    path("api/recommend/", include("recommend.urls")),
    path("api/", include("routing.urls")),

    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/swagger/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/docs/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]
