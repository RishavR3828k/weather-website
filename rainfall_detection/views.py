"""JSON endpoint for Heavy Rainfall Risk Detection."""
import logging

from django.http import JsonResponse
from django.views.decorators.http import require_GET

from .services import LocationNotFoundError, WeatherServiceError, build_rainfall_report

logger = logging.getLogger(__name__)

MAX_CITY_LENGTH = 100


def _error(message: str, status: int) -> JsonResponse:
    return JsonResponse({"error": message}, status=status)


@require_GET
def rainfall_risk_api(request):
    """GET /rainfall-risk/api/?city=<name> -> rainfall risk report as JSON."""
    city = " ".join(request.GET.get("city", "").split())
    if not city:
        return _error("Please enter a city name.", 400)
    if len(city) > MAX_CITY_LENGTH:
        return _error(f"City name must be at most {MAX_CITY_LENGTH} characters.", 400)

    replay = request.GET.get("date", "").strip() or None
    if replay:
        try:
            from weather_ml.predict import parse_replay_date
            replay = parse_replay_date(replay).isoformat()
        except ValueError as exc:
            return _error(str(exc), 400)

    try:
        report = build_rainfall_report(city, replay)
    except LocationNotFoundError as exc:
        return _error(str(exc), 404)
    except WeatherServiceError as exc:
        logger.warning("Rainfall report failed for %r: %s", city, exc)
        return _error(str(exc), 502)
    except Exception:  # noqa: BLE001 - never leak internals to the client
        logger.exception("Unexpected error building rainfall report for %r", city)
        return _error("Something went wrong while building the rainfall report.", 500)

    return JsonResponse(report)
