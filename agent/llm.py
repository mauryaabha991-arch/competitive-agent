"""LLM wrapper: the single place that talks to Gemini.

Adds timeouts, retries with backoff, model fallback and JSON parsing,
so the rest of the agent never has to worry about flaky API calls.
"""
import json
import logging
import os
import re
import time

import requests
from dotenv import load_dotenv

load_dotenv()

log = logging.getLogger("agent.llm")

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class LLMError(Exception):
    """Raised when the LLM cannot give a usable answer."""


class _Retryable(Exception):
    """Temporary problem (timeout, overload). Worth trying again."""


class _ModelGone(Exception):
    """The model name does not exist (404). Skip to the next model."""


def _models():
    primary = os.getenv("LLM_MODEL", "gemini-3.1-flash-lite")
    fallback = os.getenv("LLM_FALLBACK_MODEL")
    return [m for m in (primary, fallback) if m]


def _call_once(model, prompt, system, json_mode, timeout):
    api_key = os.getenv("LLM_API_KEY")
    if not api_key:
        raise LLMError("LLM_API_KEY is missing. Check your .env file.")

    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if json_mode:
        body["generationConfig"] = {"responseMimeType": "application/json"}

    try:
        r = requests.post(
            API_URL.format(model=model),
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            json=body,
            timeout=timeout,
        )
    except (requests.Timeout, requests.ConnectionError) as e:
        raise _Retryable(type(e).__name__) from e

    if r.status_code in RETRYABLE_STATUS:
        raise _Retryable(f"HTTP {r.status_code}")
    if r.status_code == 404:
        raise _ModelGone(f"model {model} not found")
    if r.status_code != 200:
        raise LLMError(f"HTTP {r.status_code}: {r.text[:300]}")

    try:
        parts = r.json()["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts).strip()
    except (KeyError, IndexError, ValueError) as e:
        raise _Retryable("empty or blocked response") from e


def ask_llm(prompt, system=None, json_mode=False, timeout=45, retries=3):
    """Send a prompt and return the model's text. Retries, then falls back."""
    errors = []
    for model in _models():
        for attempt in range(1, retries + 1):
            try:
                text = _call_once(model, prompt, system, json_mode, timeout)
                if text:
                    return text
                raise _Retryable("empty text")
            except _Retryable as e:
                errors.append(f"{model}: {e}")
                log.warning("LLM %s attempt %d/%d failed: %s", model, attempt, retries, e)
                if attempt < retries:
                    time.sleep(2 ** attempt)
            except _ModelGone as e:
                errors.append(str(e))
                log.warning("%s", e)
                break
        log.warning("Giving up on model %s", model)
    raise LLMError("All models failed: " + "; ".join(errors))


def _parse_json(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)  # remove code fences
    return json.loads(text)


def ask_json(prompt, system=None, timeout=45):
    """Like ask_llm, but returns parsed JSON (dict or list)."""
    text = ask_llm(prompt, system=system, json_mode=True, timeout=timeout)
    try:
        return _parse_json(text)
    except json.JSONDecodeError as e:
        log.warning("Invalid JSON from model, asking it to repair: %s", e)
        fix_prompt = (
            f"The text below was supposed to be valid JSON but failed to parse ({e}). "
            "Return only the corrected JSON, nothing else.\n\n" + text
        )
        text2 = ask_llm(fix_prompt, json_mode=True, timeout=timeout)
        try:
            return _parse_json(text2)
        except json.JSONDecodeError as e2:
            raise LLMError(f"Model returned invalid JSON twice: {e2}") from e2