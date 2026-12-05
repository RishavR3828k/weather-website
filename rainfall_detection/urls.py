from django.urls import path

from . import views

app_name = "rainfall_detection"

urlpatterns = [
    # /rainfall-risk/api/?city=Mumbai
    path("api/", views.rainfall_risk_api, name="api"),
]
