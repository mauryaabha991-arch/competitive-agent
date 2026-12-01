"""The agent: plan -> execute -> self-review -> (optionally) extend plan -> report."""
import logging

from agent.executor import execute_steps
from agent.llm import LLMError
from agent.memory import Memory
from agent.planner import create_plan, format_plan
from agent.reflector import assess_progress
from agent.reporter import build_report, fallback_report, render_markdown
from tools.report import write_report

log = logging.getLogger("agent")

MAX_REPLANS = 1  # how many times the agent may add extra steps after self-review


def run_agent(goal):
    memory = Memory()
    log.info("GOAL: %s", goal)

    plan = create_plan(goal)
    log.info(format_plan(plan))

    execute_steps(plan["steps"], goal, memory)

    for _ in range(MAX_REPLANS):
        verdict = assess_progress(goal, memory)
        if verdict["sufficient"]:
            log.info("SELF-REVIEW: enough information gathered.")
            break
        log.info("SELF-REVIEW: gaps found: %s", verdict["missing"])
        extra = verdict["extra_steps"]
        for i, step in enumerate(extra, start=len(plan["steps"]) + 1):
            step["id"] = i
        plan["steps"].extend(extra)
        log.info("Adding %d extra step(s) to the plan", len(extra))
        execute_steps(extra, goal, memory)

    try:
        report = build_report(goal, memory)
    except LLMError as e:
        log.error("Report synthesis failed: %s. Using fallback report.", e)
        report = fallback_report(goal, memory, str(e))

    saved = write_report(render_markdown(report), report, name=goal)
    if saved["ok"]:
        log.info("REPORT SAVED: %s and %s", saved["data"]["markdown_path"], saved["data"]["json_path"])
    else:
        log.error("Could not save report: %s", saved["error"])
    return report