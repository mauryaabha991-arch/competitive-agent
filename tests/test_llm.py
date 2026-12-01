import json

import pytest

from agent import llm


def test_parse_plain_json():
    assert llm._parse_json('{"a": 1}') == {"a": 1}


def test_parse_json_inside_code_fence():
    assert llm._parse_json('```json\n{"a": 1}\n```') == {"a": 1}


def test_parse_invalid_json_raises():
    with pytest.raises(json.JSONDecodeError):
        llm._parse_json("not json")


def test_falls_back_to_second_model(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "primary")
    monkeypatch.setenv("LLM_FALLBACK_MODEL", "backup")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = []

    def fake_call(model, prompt, system, json_mode, timeout):
        calls.append(model)
        if model == "primary":
            raise llm._Retryable("HTTP 503")
        return "hello"

    monkeypatch.setattr(llm, "_call_once", fake_call)
    assert llm.ask_llm("hi") == "hello"
    assert calls == ["primary", "primary", "primary", "backup"]


def test_raises_when_all_models_fail(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "primary")
    monkeypatch.setenv("LLM_FALLBACK_MODEL", "backup")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)

    def always_fail(*args, **kwargs):
        raise llm._Retryable("HTTP 503")

    monkeypatch.setattr(llm, "_call_once", always_fail)
    with pytest.raises(llm.LLMError):
        llm.ask_llm("hi")