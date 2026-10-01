"""Minimal Google Gemini REST client (no extra dependency). The key is read from the environment only."""
from __future__ import annotations

import base64
import os
import re

import requests

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "").strip()  # empty = auto-pick the newest Flash model for this key
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
LIST_URL = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=200"
_picked: str | None = None


def pick_flash(models: list[dict]) -> str | None:
    """Newest plain 'gemini-X-flash' model that supports generateContent."""
    best, best_version = None, (-1,)
    for m in models:
        name = str(m.get("name", "")).removeprefix("models/")
        match = re.fullmatch(r"gemini-(\d+(?:\.\d+)?)-flash", name)
        if match and "generateContent" in (m.get("supportedGenerationMethods") or []):
            version = tuple(int(part) for part in match.group(1).split("."))
            if version > best_version:
                best, best_version = name, version
    return best


def _model(key: str) -> str:
    global _picked
    if GEMINI_MODEL:
        return GEMINI_MODEL
    if _picked:
        return _picked
    try:
        r = requests.get(LIST_URL, timeout=20, headers={"x-goog-api-key": key})
    except requests.RequestException as exc:
        raise RuntimeError("Could not reach the Gemini API. Check your internet connection.") from exc
    if r.status_code in (400, 401, 403):
        raise RuntimeError(f"Gemini rejected the API key ({r.status_code}). Check GEMINI_API_KEY.")
    if not r.ok:
        raise RuntimeError(f"Could not list Gemini models ({r.status_code}). Set GEMINI_MODEL manually.")
    _picked = pick_flash(r.json().get("models", []))
    if not _picked:
        raise RuntimeError("No Gemini Flash model is available for this key. Set GEMINI_MODEL manually.")
    return _picked


def enabled() -> bool:
    return os.getenv("RX_PROVIDER", "ollama").strip().lower() == "gemini"


def generate(prompt: str, image_jpeg: bytes | None = None, json_mode: bool = False, max_tokens: int = 1500) -> str:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not set. Export it in the backend terminal and restart the backend.")
    parts = [{"text": prompt}]
    if image_jpeg:
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(image_jpeg).decode()}})
    config = {"temperature": 0, "maxOutputTokens": max_tokens + 2048}  # headroom for model reasoning tokens
    if json_mode:
        config["responseMimeType"] = "application/json"
    model = _model(key)
    try:
        r = requests.post(GEMINI_URL.format(model=model), timeout=120,
                          headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                          json={"contents": [{"parts": parts}], "generationConfig": config})
    except requests.RequestException as exc:
        raise RuntimeError("Could not reach the Gemini API. Check your internet connection.") from exc
    if r.status_code in (400, 401, 403):
        raise RuntimeError(f"Gemini rejected the request ({r.status_code}). Check GEMINI_API_KEY and GEMINI_MODEL ({model}).")
    if r.status_code == 404:
        raise RuntimeError(f"Gemini model '{model}' was not found. Unset GEMINI_MODEL to auto-pick, or set a current name.")
    if r.status_code == 429:
        raise RuntimeError("Gemini free-tier limit reached. Wait a minute and try again.")
    if not r.ok:
        raise RuntimeError(f"Gemini request failed ({r.status_code}).")
    try:
        candidate = r.json()["candidates"][0]
        text = "".join(p.get("text", "") for p in candidate["content"]["parts"]).strip()
    except (KeyError, IndexError, ValueError, TypeError) as exc:
        raise RuntimeError("Gemini returned no text. The image may have been blocked; try a clearer photo.") from exc
    return text

