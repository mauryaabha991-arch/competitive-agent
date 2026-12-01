"""Reporter: turns gathered notes into a structured report (JSON + Markdown)."""
import logging
from datetime import date, datetime

from agent.llm import ask_json, LLMError

log = logging.getLogger("agent.reporter")

SYSTEM = (
    "You write concise, factual research briefs. Use ONLY the notes provided. "
    "If something is not in the notes, write 'not found in gathered data'. "
    "Never invent facts, prices, names or URLs. "
    "List up to 6 competitors, but only those where the notes give a real positioning "
    "and at least one concrete strength or weakness. Never pad the list with names that "
    "have no details. "
    "When you quote a figure, say which year the source gives it for; "
    "never present an older figure as if it were current."
)

SCHEMA = """Return ONLY JSON with this shape:
{
  "title": "...",
  "executive_summary": "3-4 sentences",
  "company_overview": "2-3 sentences about the main company/subject",
  "competitors": [
    {"name": "...", "positioning": "...", "strengths": ["..."], "weaknesses": ["..."], "pricing": "..."}
  ],
  "key_insights": ["..."],
  "gaps_and_uncertainties": ["what could not be verified"]
}"""


def _as_list(v):
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def _join(v):
    return ", ".join(str(x) for x in _as_list(v)) or "not found"


def _finish(report, goal, memory):
    report["goal"] = goal
    report["generated_at"] = datetime.now().isoformat(timespec="seconds")
    report["sources"] = memory.sources()
    report["execution_trace"] = memory.trace
    return report


def build_report(goal, memory):
    prompt = (
        f"Today's date: {date.today().isoformat()}\nGoal: {goal}\n\n"
        f"Notes gathered by the research agent:\n{memory.digest(max_chars=9000)}\n\n{SCHEMA}"
    )
    report = ask_json(prompt, system=SYSTEM, timeout=90)
    if not isinstance(report, dict):
        raise LLMError("Report was not a JSON object")
    return _finish(report, goal, memory)


def fallback_report(goal, memory, reason):
    """Degraded mode: used when the LLM cannot write the report. Reports honestly."""
    facts = [f for n in memory.notes for f in n["facts"]]
    report = {
        "title": f"Partial report: {goal}",
        "executive_summary": f"The agent could not synthesise a full report ({reason}). "
                             "Raw findings are listed below.",
        "company_overview": "not available",
        "competitors": [],
        "key_insights": facts or ["No information could be gathered."],
        "gaps_and_uncertainties": ["Report synthesis failed; findings are unprocessed."],
    }
    return _finish(report, goal, memory)

def _is_missing(v):
    items = [str(x).strip().lower() for x in _as_list(v)]
    return not items or all(i.startswith("not found") or i in ("", "none", "n/a") for i in items)


def render_markdown(r):
    L = [f"# {r.get('title') or 'Report'}", "",
         f"**Goal:** {r['goal']}  ", f"**Generated:** {r['generated_at']}", "",
         "## Executive summary", str(r.get("executive_summary", "")), ""]
    if r.get("company_overview"):
        L += ["## Overview", str(r["company_overview"]), ""]

    comps = _as_list(r.get("competitors"))
    detailed = [c for c in comps if isinstance(c, dict)
                and not (_is_missing(c.get("strengths")) and _is_missing(c.get("weaknesses")))]
    thin = [str(c.get("name", "Unknown")) if isinstance(c, dict) else str(c)
            for c in comps if c not in detailed]
    if detailed or thin:
        L.append("## Competitors")
        for c in detailed:
            L += [f"### {c.get('name', 'Unknown')}",
                  f"- **Positioning:** {c.get('positioning', 'not found')}",
                  f"- **Strengths:** {_join(c.get('strengths'))}",
                  f"- **Weaknesses:** {_join(c.get('weaknesses'))}",
                  f"- **Pricing:** {c.get('pricing', 'not found')}", ""]
        if thin:
            L += ["### Also mentioned (no details found in gathered data)", ", ".join(thin), ""]

    for heading, key in (("Key insights", "key_insights"), ("Gaps and uncertainties", "gaps_and_uncertainties")):
        items = _as_list(r.get(key))
        if items:
            L += [f"## {heading}"] + [f"- {i}" for i in items] + [""]

    L.append("## Sources (pages the agent read)")
    L += [f"- [{s['title']}]({s['url']})" for s in r["sources"]] or ["- none"]

    L += ["", "## How the agent worked"]
    for t in r["execution_trace"]:
        L.append(f"- Step {t['step']} [{t['action']}] `{t['input']}` -> **{t['status']}** ({t['note']})")
    return "\n".join(L) + "\n"