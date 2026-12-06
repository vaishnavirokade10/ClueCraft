"""Gemini REST client (HTTPX). The API key never leaves the backend."""
import json
import re
import time

import httpx

from .config import settings

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class GeminiError(Exception):
    """Raised for any Gemini failure. status_code is what we return to the browser."""

    def __init__(self, message, status_code=502, code="gemini_error"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


def _extract_json(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I).strip()
    try:
        return json.loads(text)
    except ValueError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start:end + 1])
        raise


def _call(system, prompt, json_mode, temperature):
    if not settings.GEMINI_API_KEY:
        raise GeminiError("GEMINI_API_KEY is not configured. Add it to the .env file and restart the server.", 503, "gemini_not_configured")
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature, "maxOutputTokens": 8192},
    }
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    try:
        r = httpx.post(ENDPOINT.format(model=settings.GEMINI_MODEL), json=body,
                       headers={"x-goog-api-key": settings.GEMINI_API_KEY, "Content-Type": "application/json"},
                       timeout=settings.GEMINI_TIMEOUT)
    except httpx.TimeoutException:
        raise GeminiError("Gemini took too long to respond. Please try again.", 504, "gemini_timeout")
    except httpx.HTTPError:
        raise GeminiError("Could not reach the Gemini service. Check your internet connection.", 502, "gemini_network")

    if r.status_code != 200:
        try:
            msg = r.json().get("error", {}).get("message", "")
        except ValueError:
            msg = ""
        if r.status_code in (400, 401, 403) and ("API key" in msg or "API_KEY" in r.text or r.status_code in (401, 403)):
            raise GeminiError("Gemini rejected the API key. Check GEMINI_API_KEY in .env.", 502, "gemini_bad_key")
        if r.status_code == 429:
            raise GeminiError("Gemini rate limit reached. Wait a few seconds and try again.", 429, "gemini_rate_limit")
        if r.status_code == 404:
            raise GeminiError(f"Gemini model '{settings.GEMINI_MODEL}' was not found. Check GEMINI_MODEL in .env.", 502, "gemini_bad_model")
        if r.status_code >= 500:
            raise GeminiError("Gemini is temporarily unavailable. Please try again.", 502, "gemini_server")
        raise GeminiError(f"Gemini request failed ({r.status_code}). {msg}"[:300], 502, "gemini_error")

    data = r.json()
    block = (data.get("promptFeedback") or {}).get("blockReason")
    if block:
        raise GeminiError(f"Gemini blocked this request ({block}).", 422, "gemini_blocked")
    cands = data.get("candidates") or []
    if not cands:
        raise GeminiError("Gemini returned an empty response.", 502, "gemini_empty")
    cand = cands[0]
    parts = (cand.get("content") or {}).get("parts") or []
    text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    if not text:
        if cand.get("finishReason") in ("SAFETY", "RECITATION", "BLOCKLIST"):
            raise GeminiError("Gemini blocked this response.", 422, "gemini_blocked")
        raise GeminiError("Gemini returned an empty response.", 502, "gemini_empty")
    return text


def generate(system, prompt, json_mode=True, temperature=0.4):
    """Call Gemini with one retry for transient errors / malformed JSON."""
    last = None
    for attempt in range(2):
        try:
            text = _call(system, prompt, json_mode, temperature)
            return _extract_json(text) if json_mode else text
        except GeminiError as e:
            last = e
            if e.code not in ("gemini_rate_limit", "gemini_server", "gemini_timeout", "gemini_empty", "gemini_network"):
                raise
        except ValueError:
            last = GeminiError("Gemini returned malformed JSON. Please try again.", 502, "gemini_bad_json")
        if attempt == 0:
            time.sleep(1.5)
    raise last
