from django.urls import path

from . import views

app_name = "weather_ml"

urlpatterns = [
    path("predict/", views.predict_api, name="predict"),
    path("zones/", views.zones_api, name="zones"),
    path("metrics/", views.metrics_api, name="metrics"),
    path("chat/", views.chat_api, name="chat"),
]
