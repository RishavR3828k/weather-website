import json
import logging

from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from rainfall_detection.services import LocationNotFoundError, WeatherServiceError, build_rainfall_report, geocode_city

from . import assistant
from .data import load_manifest
from .predict import ReplayDateError, load_models, ml_report, parse_replay_date
from .zones import compute_zones

logger = logging.getLogger(__name__)


def _err(msg, status):
    return JsonResponse({"error": msg}, status=status)


def _clean_city(request, source):
    city = " ".join(str(source.get("city", "")).split())
    if not city:
        return None, _err("Please enter a city name.", 400)
    if len(city) > 100:
        return None, _err("City name must be at most 100 characters.", 400)
    return city, None


def _location(city):
    key = f"ml:geo:{city.casefold()}"
    loc = cache.get(key)
    if loc is None:
        loc = geocode_city(city)
        cache.set(key, loc, 24 * 3600)
    return loc


def _handle(fn):
    try:
        return fn()
    except LocationNotFoundError as e:
        return _err(str(e), 404)
    except ReplayDateError as e:
        return _err(str(e), 400)
    except (WeatherServiceError, RuntimeError) as e:
        return _err(str(e), 502)
    except Exception:  # noqa: BLE001
        logger.exception("weather_ml error")
        return _err("Something went wrong. Please try again.", 500)


def _ml_cached(loc, replay):
    key = f"ml:report:{round(loc['latitude'], 2)}:{round(loc['longitude'], 2)}:{replay}"
    rep = cache.get(key)
    if rep is None:
        rep = ml_report(loc["latitude"], loc["longitude"], replay)
        cache.set(key, rep, 600)
    return rep


@require_GET
def predict_api(request):
    """GET /ml/predict/?city=Dehradun[&date=2025-07-08] -> ML probabilities, explanation, flood indicator."""
    city, bad = _clean_city(request, request.GET)
    if bad:
        return bad

    def run():
        replay = parse_replay_date(request.GET["date"]) if request.GET.get("date") else None
        loc = _location(city)
        return JsonResponse({"location": loc, "ml": _ml_cached(loc, replay)})
    return _handle(run)


@require_GET
def zones_api(request):
    """GET /ml/zones/?city=Dehradun[&date=2025-08-19] -> 3x3 zone grid with risk scores."""
    city, bad = _clean_city(request, request.GET)
    if bad:
        return bad

    def run():
        replay = parse_replay_date(request.GET["date"]) if request.GET.get("date") else None
        loc = _location(city)
        key = f"ml:zones:{round(loc['latitude'], 2)}:{round(loc['longitude'], 2)}:{replay}"
        data = cache.get(key)
        if data is None:
            models = load_models()
            data = compute_zones(loc["latitude"], loc["longitude"], models["meta"] if models else {}, replay)
            cache.set(key, data, 600)
        return JsonResponse({"location": loc, **data})
    return _handle(run)


@require_GET
def metrics_api(request):
    """GET /ml/metrics/ -> real evaluation results of the trained models + dataset summary."""
    models = load_models()
    if models is None:
        return _err("Models are not trained yet. Run: python manage.py train_models", 404)
    manifest = load_manifest()
    dataset = [{"city": m["name"], "rows": m["rows"], "start": m["start"][:10], "end": m["end"][:10],
                "elevation": m["elevation"]} for m in manifest.values()]
    return JsonResponse({"metrics": models["metrics"], "dataset": dataset})


@require_POST
def chat_api(request):
    """POST {city, question, date?} -> {answer, source}. Facts come from our own models; Gemini only phrases them."""
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return _err("Invalid request.", 400)
    city, bad = _clean_city(request, body)
    if bad:
        return bad
    question = " ".join(str(body.get("question", "")).split())
    if not question:
        return _err("Please type a question.", 400)
    if len(question) > 300:
        return _err("Question is too long (max 300 characters).", 400)

    def run():
        replay = parse_replay_date(body["date"]) if body.get("date") else None
        loc = _location(city)
        rule = build_rainfall_report(city, replay.isoformat() if replay else None)
        ml = _ml_cached(loc, replay)
        name = ", ".join(x for x in (loc["name"], loc["admin1"], loc["country"]) if x)
        facts = assistant.build_facts(name, rule["summary"], ml, ml.get("flood") if ml.get("available") else None)
        return JsonResponse(assistant.answer(question, facts))
    return _handle(run)
