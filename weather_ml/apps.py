from django.apps import AppConfig


class WeatherMlConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "weather_ml"
    verbose_name = "Weather ML (heavy-rain model, flood risk, zones, assistant)"
