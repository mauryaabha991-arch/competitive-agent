"""Tool: web_search, using DuckDuckGo (no API key needed)."""
import logging

from ddgs import DDGS

from tools.common import ok, fail, maybe_fail

log = logging.getLogger("tools.search")


def web_search(query, max_results=6):
    """Search the web. Returns a list of {title, url, snippet}."""
    query = (query or "").strip()
    if len(query) < 2:
        return fail("Search query is empty or too short.")

    try:
        maybe_fail("web_search")
        raw = DDGS(timeout=15).text(query, max_results=max_results)
    except Exception as e:
        log.warning("web_search failed for %r: %s", query, e)
        return fail(f"{type(e).__name__}: {e}")

    results = []
    for item in raw or []:
        url = item.get("href") or item.get("url")
        if not url:
            continue
        results.append({
            "title": (item.get("title") or "").strip()[:120],
            "url": url,
            "snippet": (item.get("body") or "").strip(),
        })

    if not results:
        return fail(f"No results found for query: {query!r}")
    return ok(results)