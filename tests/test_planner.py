from agent.planner import validate_plan


def good_plan():
    return {"steps": [{"id": 1, "action": "web_search", "input": "notion competitors", "purpose": "find rivals"}]}


def test_valid_plan_passes():
    assert validate_plan(good_plan()) == []


def test_unknown_tool_is_rejected():
    plan = good_plan()
    plan["steps"][0]["action"] = "send_email"
    assert any("unknown tool" in p for p in validate_plan(plan))


def test_empty_input_is_rejected():
    plan = good_plan()
    plan["steps"][0]["input"] = "  "
    assert validate_plan(plan)


def test_too_many_steps_is_rejected():
    step = good_plan()["steps"][0]
    plan = {"steps": [dict(step) for _ in range(20)]}
    assert validate_plan(plan)


def test_non_dict_plan_is_rejected():
    assert validate_plan("nonsense")