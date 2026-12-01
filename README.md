# Autonomous Research Agent

An autonomous AI agent that takes a high-level goal in plain English (for example *"Produce a competitive-landscape brief for Notion"*), plans the work itself, uses tools to gather live information from the web, recovers from failures, reviews its own progress, and produces a structured report.

All decisions (planning, choosing which page to read, how to react to a failure, whether enough evidence exists) are made by an LLM at run time. There are no hardcoded answers, canned responses or fixed rules about the research topic, and no dataset is used. All data is fetched live.

## What it does

1. **Plans** before acting. The plan is printed and logged before any tool runs.
2. **Executes** the plan step by step with two real tools: `web_search` and `fetch_page` (a third, `write_report`, saves the output).
3. **Self-corrects**: when a step fails, a reflector (LLM) decides whether to retry (with a reworded query or a different page) or skip.
4. **Reviews itself**: after the plan finishes, it judges whether it has enough evidence and, if not, adds extra steps.
5. **Reports**: writes a structured report as Markdown and JSON, listing only pages it actually read, plus a trace of what it did and why.

See `docs/architecture.png` for the architecture and control-flow diagram.

## Requirements

- Python 3.10 or newer
- A free Gemini API key from [Google AI Studio](https://aistudio.google.com)
- Internet access

## Installation

```bash
# 1. Get the code
git clone https://github.com/mauryaabha991-arch/competitive-agent
cd competitive-agent

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure your API key
copy .env.example .env         # Windows
# cp .env.example .env         # macOS / Linux
```

Open `.env` and set your key:

```
LLM_API_KEY=your_real_key_here
LLM_MODEL=gemini-3.1-flash-lite
LLM_FALLBACK_MODEL=gemini-3.5-flash-lite
```

`LLM_FALLBACK_MODEL` is used automatically if the main model times out or is overloaded. Model names change over time; if you get a 404 for a model, pick a current one from the model list in AI Studio and update `.env` (no code change needed).

## Usage

```bash
python main.py "Produce a competitive-landscape brief for Figma"
```

A run takes roughly 2 to 4 minutes. You will see the plan, then each step with its tool calls, failures and recoveries, then the path of the saved report.

### Demonstrating error recovery

The `--inject-failure` flag makes the first call to a tool fail with a timeout, so you can watch the agent recover:

```bash
python main.py "Produce a competitive-landscape brief for Zoom" --inject-failure web_search --inject-failure fetch_page
```

Real failures also occur naturally during runs (search engines returning no results, HTTP 429 or 404 from websites, LLM timeouts), and the agent handles them the same way.

### Output

| Location | Content |
|---|---|
| `reports/*.md` | Readable brief: summary, competitors, insights, gaps, sources, and "How the agent worked" |
| `reports/*.json` | The same report as structured JSON |
| `runs/run_*.log` | Full transcript: plan, every tool call, failures, retries and decisions |

Ready-made examples (a normal run, a run with injected failures, and an ambiguous goal) are in `reports/` and `docs/sample_runs.txt`.

## Running the tests

```bash
python -m pytest -v
```

The 20 tests cover plan validation, JSON parsing, LLM retry and model fallback, the tools (including bad input and injected failures), memory, and executor recovery. They use mocks, so they run offline and make no LLM calls.

## Project structure

```
main.py              CLI entry point
agent/
  llm.py             LLM wrapper: timeout, retries with backoff, model fallback, JSON repair
  planner.py         Goal -> validated JSON plan
  executor.py        Runs steps, chooses URLs, extracts facts, retries failed steps
  reflector.py       Decides retry/skip after failures; judges if evidence is sufficient
  reporter.py        Builds the structured report (sources and trace added by code)
  memory.py          Search results, facts, pages tried, execution trace
  agent.py           Top-level flow: plan -> execute -> self-review -> report
  logger.py          Console + per-run log file
tools/
  common.py          Standard {ok, data, error} result and failure injection
  search.py          web_search (DuckDuckGo via the ddgs library)
  fetch.py           fetch_page (requests + BeautifulSoup)
  report.py          write_report (Markdown + JSON)
tests/               pytest suite
docs/                architecture diagram, write-up, sample runs, development log
```

## Design notes

- **Custom agent loop, no framework.** Keeps the control flow explicit and easy to explain.
- **Every LLM call goes through one wrapper** (`agent/llm.py`) that adds timeouts, exponential backoff, a fallback model and a JSON repair step.
- **Tools return a standard `{ok, data, error}` result**, so the executor treats failures uniformly instead of relying on exceptions.
- **No invented sources.** The LLM picks URLs only from real search results, and the report's source list is built by code from pages that were actually read.
- **Honest reporting.** The report says "not found in gathered data" instead of guessing, and has a "Gaps and uncertainties" section.

## Assumptions and limitations

- Web search and page fetching are live. No mock data is used. Failures in the demo run are injected deliberately with `--inject-failure`.
- Search comes from third-party engines through the `ddgs` library; they sometimes rate-limit or return nothing, so results vary between runs.
- Pages that need JavaScript to render cannot be read.
- Lite Gemini models are fast and cheap but less capable than larger ones.
- Competitors for which the sources contain no details are listed only as "also mentioned".

## Troubleshooting

- **404 "model not found"**: update `LLM_MODEL` in `.env` to a current model name.
- **Timeouts or HTTP 503 from the LLM**: temporary overload; the agent retries and falls back automatically.
- **"Application Control policy has blocked this file" (Windows)**: this project deliberately avoids packages with compiled components where possible (it calls the Gemini REST API directly rather than using the Google SDK). If a package is still blocked on your machine, check your Windows Smart App Control settings.
