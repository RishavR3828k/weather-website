"""Root URL configuration for WeatherScope."""
from django.urls import include, path
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.generic import TemplateView

urlpatterns = [
    # Existing dashboard (templates/index.html) served as the homepage.
    path("", ensure_csrf_cookie(TemplateView.as_view(template_name="index.html")), name="home"),
    # NEW: Heavy Rainfall Risk Detection JSON API -> /rainfall-risk/api/?city=...
    path("rainfall-risk/", include("rainfall_detection.urls")),
    # NEW: ML predictions, flood indicator, risk zones, model metrics, assistant -> /ml/...
    path("ml/", include("weather_ml.urls")),
]
