# Development log

Started: 30 Nov 2026, ~18:50. Time so far: ~2.5 hrs.
Environment: Windows 11, Python 3.14.7, VS Code, venv, Git.

## Design decisions
- Custom plan -> act -> reflect loop (no agent framework), so all logic is mine and explainable.
- All LLM calls go through agent/llm.py: timeout, retries with backoff, model fallback, JSON repair.
- Planner validates the LLM's plan and sends specific problems back for a retry.
- Model names live in .env so they can change without code changes.
- All tools return a standard {ok, data, error} result.
- Failure injection is built into the tools so recovery can be demonstrated and tested.
- html.parser used instead of lxml (Windows Application Control blocked a compiled package).
- Page text is truncated to 4000 chars to control token cost.
- A log file is written to runs/ on every run, so transcripts are created automatically.
- Tools were tested in isolation (bad input, 404, injected failures) before connecting them to the agent.

## Problems hit and fixed
1. Windows Application Control blocked pydantic's DLL, so google-genai would not import. Switched to Gemini's REST API via requests.
2. gemini-2.5-flash returned 404 (retired for new users). Listed models from the API and chose a current one.
3. gemini-3.8-flash timed out at 90s; gemini-flash-latest and gemini-3.5-flash returned 503. Tested several models, chose gemini-3.1-flash-lite (primary) and gemini-3.5-flash-lite (fallback), and built retry and fallback logic around this real failure.
4. The planner guessed the year "2024" because the LLM does not know today's date. Fixed by injecting the date into the prompt and adding a rule against guessing the year.
5. Text encoding bug: requests guessed the wrong encoding, giving garbled characters. Fixed by parsing raw bytes.
6. Search library noise and rate limits: ddgs queries several engines; some (Brave 429, DuckDuckGo 202) refuse requests but it falls back to others. Silenced its log chatter.
7. Messy search titles: one engine glued several titles together. Capped title length at 120 characters.

## Assumptions and mock data
- Web search and page fetching are live. No mock data.
- Failures are injected deliberately with a flag, to demonstrate recovery.

## Limitations noted so far
- Lite models are less capable than full models.
- Search results depend on third-party engines that can rate-limit, so results vary between runs.

## Steps 6-8: agent loop, tests, final runs
- Architecture: Planner -> Executor -> Reflector -> Reporter, sharing one Memory object.
- The planner only describes which page to read; the executor asks the LLM to pick a real URL from search results, so the agent never invents URLs.
- On a tool failure the reflector (LLM) decides retry or skip; web_search retries may use a reworded query; fetch_page retries pick a different page. Max 3 attempts per step.
- Self-review: after the plan runs, the agent judges whether it has enough information and may add extra steps (one replan round).
- Report sources and the execution trace are added by code, not the LLM, so URLs cannot be hallucinated.
- If report synthesis fails, a degraded fallback report is produced instead of crashing.

### More problems hit and fixed
8. The reflector reintroduced the year-guessing bug ("2024") because its prompts lacked today's date. Added the date to every prompt that can produce queries.
9. The reflector LLM treated the current year (2026) as "a future date" and switched to 2025. Fixed with firmer wording stating the current year explicitly.
10. Long multi-"vs" queries returned "No results found". Added a guard that rewrites over-long reflector queries into 3-6 word queries.
11. Self-review added extra search steps without page reads, so gaps were filled only by snippets. It must now follow every extra search with a fetch_page step, may not put URLs in fetch inputs, and may not re-read pages already read.
12. The report detailed only 2 competitors. I added a "minimum 3 competitors" prompt rule, which made it pad the list with names that had no data. Fixed: only competitors with real details are listed; data-less names go to an "Also mentioned" line. Lesson: forcing a minimum count pushes an LLM to pad.
13. The report presented 2025 figures as "as of December 2026". The reporter must now state the year each source gives for a figure.
14. The execution trace listed a skipped step twice. Cleaned so each step ends with exactly one final status.
15. The planner now states its interpretation of an ambiguous goal in goal_summary.

### Real failures observed in runs (recovered by the agent, not staged)
- Search engines returned "No results found" repeatedly; the reflector reworded queries or skipped the step.
- LLM ReadTimeout errors were absorbed by the wrapper's retries.
- A website returned HTTP 429; the agent picked a different page and succeeded.

### Testing
- 20 pytest tests (planner validation, JSON parsing, model fallback, tools, memory, executor recovery). All use mocks, so they run offline without LLM calls.

### Final sample runs (recorded after the last code change)
1. Normal run: Figma
2. Injected failures in both tools: Zoom
3. Ambiguous goal: Mercury (agent chose the fintech meaning on its own)

### Totals
- Total time so far: ~6 hrs.
- Assumptions: web search and page fetching are live; failures in run 2 are injected deliberately with --inject-failure; no mock data.
- Limitations: lite models are less capable than full models; search engines rate-limit, so results vary between runs; JavaScript-only pages cannot be read; competitors without data in the sources are not analysed.

### Final verification
- pytest: 20 passed (Python 3.14.7, pytest 9.2.0).
- Deliverables created: architecture diagram (docs/architecture.png), README, one-page write-up (docs/writeup.md), combined sample runs (docs/sample_runs.txt).