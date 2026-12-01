"""Executor: runs plan steps one by one, calls tools, and recovers from failures."""
import logging
import time

from agent import reflector
from agent.llm import ask_json, LLMError
from tools.common import fail
from tools.fetch import fetch_page
from tools.search import web_search

log = logging.getLogger("agent.executor")

MAX_ATTEMPTS = 3


def _choose_url(step, goal, memory):
    """The planner only describes which page to read; the LLM now picks a real URL."""
    candidates = memory.unfetched_results()[:15]
    if not candidates:
        return None, "no candidate URLs left"
    listing = "\n".join(
        f"{i}. {c['title']} | {c['url']} | {c['snippet'][:150]}"
        for i, c in enumerate(candidates, start=1)
    )
    prompt = (
        f"Research goal: {goal}\n"
        f"Current step: {step['input']}\n"
        f"Purpose: {step['purpose']}\n\n"
        f"Candidate pages (from earlier searches):\n{listing}\n\n"
        "Pick the single most useful page to read for this step. Prefer substantive articles, "
        "official sites and comparisons over generic listings.\n"
        'Return ONLY JSON: {"url": "<exact url from the list>", "reason": "<short reason>"}'
    )
    url, reason = None, ""
    try:
        answer = ask_json(prompt)
        if isinstance(answer, dict):
            url = answer.get("url")
            reason = str(answer.get("reason", ""))
    except LLMError as e:
        log.warning("URL choice failed (%s)", e)

    if url not in {c["url"] for c in candidates}:
        url = candidates[0]["url"]
        reason = "fallback: took the top remaining search result"
    return url, reason


def _extract_facts(goal, page):
    """Turn raw page text into a few concise facts relevant to the goal."""
    prompt = (
        f"Research goal: {goal}\n"
        "Below is text from a web page. Extract up to 6 concise, specific facts relevant to the goal "
        "(names, features, pricing, positioning, strengths, weaknesses). "
        "Use ONLY information present in the text.\n"
        'Return ONLY JSON: {"facts": ["..."], "relevance": "high" or "medium" or "low"}\n\n'
        f"Page title: {page['title']}\nPage text:\n{page['text']}"
    )
    try:
        out = ask_json(prompt)
        if isinstance(out, dict):
            facts = [str(f) for f in (out.get("facts") or [])][:6]
            return facts, str(out.get("relevance", "medium"))
    except LLMError as e:
        log.warning("Fact extraction failed (%s); keeping raw text excerpt", e)
    return [page["text"][:400]], "unknown"


def run_step(step, goal, memory):
    """Run one plan step with up to MAX_ATTEMPTS tries. Returns True if it succeeded."""
    action = step["action"]
    current_input = step["input"]
    last_error = ""

    for attempt in range(1, MAX_ATTEMPTS + 1):
        log.info("Step %d [%s] attempt %d/%d: %s", step["id"], action, attempt, MAX_ATTEMPTS, current_input)
        url = None

        if action == "web_search":
            result = web_search(current_input)
        else:
            url, why = _choose_url(step, goal, memory)
            if url is None:
                result = fail(why)
            else:
                log.info("  chose page: %s (%s)", url, why)
                result = fetch_page(url)
                memory.mark_attempted(url)  # never pick the same page twice

        shown_input = url or current_input

        if result["ok"]:
            status = "ok" if attempt == 1 else "recovered"
            if action == "web_search":
                memory.add_search(result["data"])
                note = f"{len(result['data'])} results"
                log.info("  found %s", note)
            else:
                page = result["data"]
                facts, relevance = _extract_facts(goal, page)
                memory.add_note(page["url"], page["title"], facts, relevance)
                note = f"{len(facts)} facts, relevance {relevance}"
                log.info("  read page, extracted %s", note)
            if attempt > 1:
                note += f" (succeeded on attempt {attempt})"
            memory.record(step["id"], action, shown_input, status, note)
            return True

        last_error = result["error"]
        log.warning("  FAILED: %s", last_error)
        if attempt == MAX_ATTEMPTS:
            break

        decision = reflector.decide_after_failure(goal, step, shown_input, last_error, attempt, MAX_ATTEMPTS)
        log.info("  reflector decided: %s (%s)", decision["decision"], decision["reason"])
        if decision["decision"] != "retry":
            break
        memory.record(step["id"], action, shown_input, "failed", f"{last_error} -> retry")
        if action == "web_search" and decision.get("new_input"):
            current_input = str(decision["new_input"])
        time.sleep(attempt)  # short backoff

    memory.record(step["id"], action, current_input, "skipped", last_error)
    log.warning("  Step %d skipped after failure", step["id"])
    return False


def execute_steps(steps, goal, memory):
    for step in steps:
        run_step(step, goal, memory)