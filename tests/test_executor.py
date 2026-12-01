from agent import executor
from agent.memory import Memory

STEP = {"id": 1, "action": "web_search", "input": "notion", "purpose": "find rivals"}


def test_step_recovers_after_one_failure(monkeypatch):
    calls = {"n": 0}

    def flaky_search(query):
        calls["n"] += 1
        if calls["n"] == 1:
            return {"ok": False, "data": None, "error": "timeout"}
        return {"ok": True, "data": [{"title": "T", "url": "https://a.com", "snippet": "s"}], "error": None}

    monkeypatch.setattr(executor, "web_search", flaky_search)
    monkeypatch.setattr(executor.reflector, "decide_after_failure",
                        lambda *a, **k: {"decision": "retry", "new_input": "", "reason": "transient"})
    monkeypatch.setattr(executor.time, "sleep", lambda s: None)

    memory = Memory()
    assert executor.run_step(STEP, "goal", memory) is True
    assert memory.trace[-1]["status"] == "recovered"


def test_step_is_skipped_when_reflector_gives_up(monkeypatch):
    monkeypatch.setattr(executor, "web_search",
                        lambda q: {"ok": False, "data": None, "error": "boom"})
    monkeypatch.setattr(executor.reflector, "decide_after_failure",
                        lambda *a, **k: {"decision": "skip", "new_input": "", "reason": "hopeless"})
    monkeypatch.setattr(executor.time, "sleep", lambda s: None)

    memory = Memory()
    assert executor.run_step(STEP, "goal", memory) is False
    assert memory.trace[-1]["status"] == "skipped"