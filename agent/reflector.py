"""Reflector: the agent's self-correction. Decides how to react to failures
and judges whether enough information has been gathered."""
import logging
from datetime import date

from agent.llm import ask_json, LLMError
from agent.planner import validate_plan

log = logging.getLogger("agent.reflector")


def _shorten_query(query):
    """Ask the LLM to rewrite an over-long search query as a short one."""
    try:
        out = ask_json(
            "Rewrite this web search query as a SHORT query of 3 to 6 words, keeping the most "
            f'important names and topic. Query: "{query}"\n'
            'Return ONLY JSON: {"query": "..."}'
        )
        q = str(out.get("query", "")).strip() if isinstance(out, dict) else ""
        if 1 < len(q.split()) <= 8:
            return q
    except LLMError:
        pass
    return " ".join(query.split()[:6])


def decide_after_failure(goal, step, used_input, error, attempt, max_attempts):
    """Ask the LLM what to do after a failed step. Returns {decision, new_input, reason}."""
    prompt = f"""A step in an autonomous research agent failed.
Today's date: {date.today().isoformat()}. The current year is {date.today().year}; this year and earlier are NOT in the future. Never replace the current year with an older one, and prefer queries with no year at all.
Overall goal: {goal}
Step purpose: {step['purpose']}
Tool: {step['action']}
Input used: {used_input}
Error: {error}
This was attempt {attempt} of {max_attempts}.

Decide what to do next:
- "retry": try again. For web_search you may give "new_input" (a better or reworded query).
  For fetch_page the executor will automatically pick a different page, so new_input is not needed.
  For temporary errors such as timeouts, retrying with the same input is reasonable.
- "skip": give up on this step and continue the plan (when retrying is unlikely to help).

Return ONLY JSON: {{"decision": "retry" or "skip", "new_input": "...", "reason": "..."}}"""
    try:
        out = ask_json(prompt)
    except LLMError as e:
        return {"decision": "skip", "new_input": "", "reason": f"reflector unavailable ({e})"}
    if not isinstance(out, dict) or out.get("decision") not in ("retry", "skip"):
        return {"decision": "skip", "new_input": "", "reason": "reflector gave an invalid answer"}
    out.setdefault("new_input", "")
    out.setdefault("reason", "")
    new_q = str(out["new_input"]).strip()
    if out["decision"] == "retry" and step["action"] == "web_search" and len(new_q.split()) > 8:
        log.info("Reflector query too long (%d words); shortening it", len(new_q.split()))
        out["new_input"] = _shorten_query(new_q)
    return out


def assess_progress(goal, memory):
    """Judge whether enough has been gathered. Returns {sufficient, missing, extra_steps}."""
    prompt = f"""You are the self-review module of a research agent.
Today's date: {date.today().isoformat()}. The current year is {date.today().year}; this year and earlier are NOT in the future. Never replace the current year with an older one, and prefer queries with no year at all.
Goal: {goal}

What the agent has gathered so far:
{memory.digest()}

Is this enough to write a good, well-supported report for the goal?
If not, propose up to 4 extra steps to fill the gaps. Allowed tools: web_search, fetch_page.
IMPORTANT: search snippets are thin evidence, so every web_search step must be followed by a fetch_page step that reads the best result (describe it, e.g. "best result from the previous search").
For fetch_page steps, describe the page in words (e.g. "best result from the previous search"). NEVER put a URL in the input.
Do NOT propose reading any page that is already listed above under FACTS FROM PAGES READ.
Return ONLY JSON:
{{"sufficient": true or false, "missing": "what is missing", "extra_steps": [{{"action": "web_search", "input": "...", "purpose": "..."}}]}}"""
    try:
        out = ask_json(prompt)
    except LLMError as e:
        log.warning("Progress assessment failed: %s", e)
        return {"sufficient": True, "missing": "", "extra_steps": []}
    if not isinstance(out, dict):
        return {"sufficient": True, "missing": "", "extra_steps": []}

    extra = out.get("extra_steps") or []
    sufficient = bool(out.get("sufficient", True))
    if not sufficient and extra:
        problems = validate_plan({"steps": extra})
        if problems:
            log.warning("Ignoring invalid extra steps: %s", problems)
            extra = []
    return {"sufficient": sufficient or not extra, "missing": str(out.get("missing", "")), "extra_steps": extra}