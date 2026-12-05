"""
Explainable assistant. Facts (numbers + SHAP-style attributions) are computed by our own code;
Gemini only turns them into friendly language. If no API key / any failure -> built-in answers.
"""
from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

from django.conf import settings

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are the explanation assistant of a weather-risk dashboard. Answer ONLY using the FACTS JSON given. "
    "Never invent numbers, places or forecasts. Use the explain.raises_risk / lowers_risk percentages when asked why. "
    "If the facts do not contain the answer, say so. Be concise (max 110 words), plain language, no markdown tables. "
    "Always remind in one short sentence that this is a model-based indicator and not an official warning when the "
    "question is about safety or flooding."
)
HELP = ("I can explain this location's heavy-rain risk. Try: “Why is the risk high?”, “Will it flood tonight?”, "
        "“What should I do?”, “How sure are you?” or “What is the soil saturation?”")
DISCLAIMER = " (Model-based indicator, not an official warning.)"


def build_facts(location, rule, ml, flood):
    facts = {"location": location, "rule_based": rule}
    if ml and ml.get("available"):
        e = ml["explain"]["24h"]
        facts["ml"] = {k: ml.get(k) for k in ("mode", "asof", "prob_6h", "prob_24h", "alert_6h", "alert_24h",
                                              "threshold_6h", "threshold_24h", "temp_next24_c", "snapshot",
                                              "forecast_rain_next_24h_mm", "actual")}
        facts["ml"]["explain"] = ml["explain"]
        facts["ml"]["targets"] = ml["targets"]
    else:
        facts["ml"] = {"available": False}
    facts["flood"] = flood
    return facts


def ask_gemini(question: str, facts: dict) -> str | None:
    key = getattr(settings, "GEMINI_API_KEY", "")
    if not key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": f"FACTS (JSON):\n{json.dumps(facts, default=str)}\n\nQUESTION: {question}"}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 600, "thinkingConfig": {"thinkingBudget": 0}},
    }
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            data = json.loads(r.read().decode("utf-8"))
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts).strip()
        return text or None
    except urllib.error.HTTPError as e:
        logger.warning("Gemini HTTP %s", e.code)   # never log the key
    except Exception as e:  # noqa: BLE001
        logger.warning("Gemini failed: %s", type(e).__name__)
    return None


def _pct(p):
    return "unknown" if p is None else f"{p * 100:.0f}%"


def _drivers(items):
    return ", ".join(f"{i['share_pct']}% {i['group'].lower()}" for i in items[:3]) or "no single dominant factor"


def answer_rules(question: str, facts: dict) -> str:
    q = question.lower()
    ml, flood, rule = facts.get("ml", {}), facts.get("flood") or {}, facts.get("rule_based") or {}
    loc = facts.get("location", "this location")
    has_ml = ml.get("prob_24h") is not None
    snap = ml.get("snapshot") or {}
    if any(w in q for w in ("why", "reason", "explain", "because", "cause")):
        if not has_ml:
            return f"The ML model is unavailable, so I can only say the rule-based risk for {loc} is {rule.get('risk_category', 'unknown')}."
        e = ml["explain"]["24h"]
        txt = (f"For {loc}, the model gives {_pct(ml['prob_24h'])} chance of heavy rain in 24 h "
               f"({_pct(ml['prob_6h'])} in 6 h). What pushes the risk UP: {_drivers(e['raises_risk'])}. "
               f"What keeps it DOWN: {_drivers(e['lowers_risk'])}.")
        if snap.get("rain_24h") is not None:
            txt += f" Rain in the last 24 h: {snap['rain_24h']} mm."
        return txt
    if any(w in q for w in ("flood", "tonight", "tomorrow", "will it", "overflow", "waterlog")):
        lvl = flood.get("label", "unknown")
        txt = f"Flood indicator for {loc}: {lvl}. " + " ".join((flood.get("reasons") or [])[:3])
        return txt + DISCLAIMER
    if any(w in q for w in ("do", "safe", "precaution", "prepare", "advice", "recommend")):
        cat = rule.get("risk_category")
        tips = {"Low": "No special precautions needed; carry an umbrella if showers are forecast.",
                "Moderate": "Allow extra travel time, drive carefully, and keep drains near your home clear.",
                "High": "Avoid non-essential travel and flooded roads, move valuables up, keep a torch and power bank ready.",
                "Extreme": "Stay indoors, avoid all travel, be ready to evacuate if told to, and call emergency services if in danger."}
        return f"Rule-based risk is {cat}. " + tips.get(cat, "Check your local weather service for guidance.") + DISCLAIMER
    if any(w in q for w in ("sure", "confiden", "accurate", "reliab", "trust")):
        return ("The heavy-rain model is trained on 5 years of hourly data and tested on an unseen year. "
                "Heavy rain is rare, so alerts include false alarms: see the Model performance page for exact precision/recall. "
                f"Current probability: {_pct(ml.get('prob_24h'))} (24 h)." + DISCLAIMER)
    if "soil" in q or "saturat" in q:
        s = flood.get("saturation_pct")
        return f"Soil saturation for {loc} is {s:.0f}% of its usual range." if s is not None else "Soil saturation data is unavailable."
    if any(w in q for w in ("rain", "rainfall", "how much")):
        return (f"Rule-based: up to {rule.get('max_3h_mm')} mm in 3 h and {rule.get('max_24h_mm')} mm in 24 h "
                f"({rule.get('risk_category')} risk). ML heavy-rain probability: {_pct(ml.get('prob_24h'))} in 24 h.")
    return HELP


def answer(question: str, facts: dict) -> dict:
    text = ask_gemini(question, facts)
    if text:
        return {"answer": text, "source": "gemini"}
    return {"answer": answer_rules(question, facts), "source": "built-in"}
