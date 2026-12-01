# Write-up: Autonomous Research Agent

**Goal chosen:** competitive-landscape briefs from live web data (a given company name in, a structured report out). **Stack:** Python, Gemini (REST API), DuckDuckGo search, requests and BeautifulSoup, pytest.

## Design decisions

**Plan, act, reflect, report, in a custom loop.** I wrote the control flow myself instead of using a framework, so every decision point is visible and explainable. A planner turns the goal into a JSON plan and validates it (known tools, step count, non-empty fields); if the plan is invalid, the specific problems are sent back to the LLM. The plan is printed before any tool runs.

**Autonomy lives in the LLM, structure lives in code.** The LLM decides the plan, which page to read from real search results, how to react to a failure (retry with a reworded query, try another page, or skip) and whether the evidence is sufficient. Code enforces the guardrails: three attempts per step, validated tool inputs, and one replan round.

**Uniform tool results.** Every tool returns `{ok, data, error}`, so failures (404, 429, timeouts, non-HTML pages, empty searches) are handled by the same recovery path. A failure-injection switch (`--inject-failure`) lets me demonstrate recovery on demand, and real failures happened in every run too.

**One resilient LLM wrapper.** Gemini calls go through a single function with timeouts, exponential backoff, automatic fallback to a second model and a JSON repair step. I built it in response to real problems: a retired model (404), an overloaded model (503) and read timeouts.

**Hard to hallucinate sources.** The LLM can only choose URLs that appeared in search results, and the report's source list and execution trace are written by code from what the agent actually read. The reporter must say "not found in gathered data" rather than guess, and lists data-less competitors only as "also mentioned".

**Self-review.** After the plan, the agent judges whether it has enough evidence and, if not, adds extra search-and-read steps. In practice it found genuine gaps (e.g. AI features, pricing, market share).

## Issues found by testing the agent on itself

The reflector reintroduced a wrong year in queries and treated the current year as "in the future" (fixed by stating the date and year explicitly); long queries returned no results (fixed with a query-shortening guard); a "minimum three competitors" rule made the model pad the report with empty entries (rule removed, rendering changed); old-year figures were presented as current (reporter must state each figure's year). Twenty mock-based pytest tests cover planning, parsing, fallback, tools, memory and recovery.

## Limitations

- Search depends on third-party engines that rate-limit, so results vary between runs and some searches return nothing.
- JavaScript-only pages cannot be read; page text is truncated to 4,000 characters to control cost.
- Lite models are fast but less accurate than larger models; facts are extracted from a single page at a time with no cross-source verification.
- Self-review runs one replan round; an unusually thin topic can still end with an incomplete report (which then says so).
- No formal evaluation score: quality was judged by reading reports and logs.

## With more time

1. Add an LLM-as-judge check that verifies each claim in the report against the stored page text and flags unsupported claims.
2. Cross-check key facts across at least two sources and report disagreements.
3. Use a proper search API (and a headless browser for JavaScript pages) instead of scraping-style search.
4. Add a vector store so facts can be retrieved by relevance rather than packed into one prompt, and run page reads in parallel.
5. Build a small benchmark of goals with a scoring rubric to measure changes objectively instead of by inspection.
