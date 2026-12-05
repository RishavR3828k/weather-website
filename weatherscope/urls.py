"""Root URL configuration for WeatherScope."""
from django.urls import include, path, re_path
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.generic import TemplateView

PAGES = "temperature|rainfall|humidity|forecast|compare|citycompare|rainrisk|riskmap|modelperf"
_home = ensure_csrf_cookie(TemplateView.as_view(template_name="index.html"))

urlpatterns = [
    # Existing dashboard (templates/index.html) served as the homepage.
    path("", ensure_csrf_cookie(TemplateView.as_view(template_name="index.html")), name="home"),
    # NEW: Heavy Rainfall Risk Detection JSON API -> /rainfall-risk/api/?city=...
    # One route per sidebar tab (same page; the front end opens the matching tab on load).
    re_path(rf"^(?:{PAGES})/$", _home, name="page"),
    path("rainfall-risk/", include("rainfall_detection.urls")),
    # NEW: ML predictions, flood indicator, risk zones, model metrics, assistant -> /ml/...
    path("ml/", include("weather_ml.urls")),
]
