"""Planner: turns a high-level goal into a step-by-step plan (before acting)."""
import logging

from agent.llm import ask_json, LLMError
from datetime import date

log = logging.getLogger("agent.planner")

# Tools the agent is allowed to plan with. The executor implements these.
TOOLS = {
    "web_search": "Search the web. input = a short search query. Returns titles, URLs and snippets.",
    "fetch_page": "Read one web page. input = a description of which page to read "
                  "(e.g. 'the official pricing page of Notion', or 'best result from step 1'). "
                  "The executor chooses the actual URL from earlier search results.",
}

MAX_STEPS = 8

SYSTEM_PROMPT = """You are the planning module of an autonomous research agent.
Break the user's goal into a short, ordered list of concrete steps that use ONLY the tools provided.
Rules:
- Use between 3 and {max_steps} steps.
- Every step must have: "id" (1, 2, 3...), "action" (a tool name), "input" (string), "purpose" (why this step is needed).
- Start with web_search steps to find information, then use fetch_page to read the most useful pages.
- Do NOT include a step for writing the final report. The agent does that automatically afterwards.
- Never guess the year. Use today's date if a year is needed, or leave years out of queries.
- If the goal is ambiguous (for example a name with several meanings), choose the most likely interpretation and state that assumption in goal_summary.
- Search queries must be short and specific.
Return ONLY JSON in this shape:
{{"goal_summary": "...", "steps": [{{"id": 1, "action": "web_search", "input": "...", "purpose": "..."}}]}}"""


def _tool_list():
    return "\n".join(f"- {name}: {desc}" for name, desc in TOOLS.items())


def validate_plan(plan):
    """Return a list of problems with the plan. Empty list means the plan is valid."""
    problems = []
    if not isinstance(plan, dict) or not isinstance(plan.get("steps"), list):
        return ["Plan must be a JSON object with a 'steps' list."]
    steps = plan["steps"]
    if not 1 <= len(steps) <= MAX_STEPS:
        problems.append(f"Plan must have 1 to {MAX_STEPS} steps, got {len(steps)}.")
    for i, step in enumerate(steps, start=1):
        if not isinstance(step, dict):
            problems.append(f"Step {i} is not an object.")
            continue
        if step.get("action") not in TOOLS:
            problems.append(f"Step {i} uses unknown tool {step.get('action')!r}. Allowed: {list(TOOLS)}.")
        if not str(step.get("input", "")).strip():
            problems.append(f"Step {i} has an empty input.")
        if not str(step.get("purpose", "")).strip():
            problems.append(f"Step {i} has no purpose.")
    return problems


def create_plan(goal, attempts=3):
    """Ask the LLM for a plan; if it is invalid, tell it what was wrong and retry."""
    system = SYSTEM_PROMPT.format(max_steps=MAX_STEPS)
    prompt = (
        f"Today's date: {date.today().isoformat()}\n"
        f"Available tools:\n{_tool_list()}\n\nUser goal: {goal}"
    )
    last_problems = []

    for attempt in range(1, attempts + 1):
        full_prompt = prompt
        if last_problems:
            full_prompt += "\n\nYour previous plan was rejected for these reasons:\n- " \
                           + "\n- ".join(last_problems) + "\nFix them and return the plan again."
        plan = ask_json(full_prompt, system=system)
        last_problems = validate_plan(plan)
        if not last_problems:
            # Normalise ids so they are always 1..n
            for i, step in enumerate(plan["steps"], start=1):
                step["id"] = i
            log.info("Plan accepted on attempt %d", attempt)
            return plan
        log.warning("Plan rejected (attempt %d): %s", attempt, last_problems)

    raise LLMError("Could not produce a valid plan: " + "; ".join(last_problems))


def format_plan(plan):
    """Human-readable plan for the console and the logs."""
    lines = ["", "=" * 60, "PLAN", "=" * 60]
    if plan.get("goal_summary"):
        lines.append(f"Goal: {plan['goal_summary']}")
        lines.append("")
    for s in plan["steps"]:
        lines.append(f"Step {s['id']}: [{s['action']}] {s['input']}")
        lines.append(f"         why: {s['purpose']}")
    lines.append("=" * 60)
    return "\n".join(lines)