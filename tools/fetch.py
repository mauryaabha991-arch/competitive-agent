"""Tool: fetch_page. Downloads a web page and returns clean, truncated text."""
import logging
import re

import requests
from bs4 import BeautifulSoup

from tools.common import ok, fail, maybe_fail

log = logging.getLogger("tools.fetch")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; ResearchAgent/1.0; +learning project)",
    "Accept": "text/html,application/xhtml+xml",
}
MAX_CHARS = 4000  # keep what we send to the LLM small


def fetch_page(url, max_chars=MAX_CHARS, timeout=15):
    """Fetch a URL and return {url, title, text, truncated}."""
    url = (url or "").strip()
    if not url.startswith(("http://", "https://")):
        return fail(f"Invalid URL: {url!r} (must start with http:// or https://)")

    try:
        maybe_fail("fetch_page")
        r = requests.get(url, headers=HEADERS, timeout=timeout)
    except requests.RequestException as e:
        log.warning("fetch_page failed for %s: %s", url, e)
        return fail(f"{type(e).__name__}: {e}")
    except TimeoutError as e:
        return fail(str(e))

    if r.status_code != 200:
        return fail(f"HTTP {r.status_code} when fetching {url}")

    content_type = r.headers.get("Content-Type", "")
    if "html" not in content_type and "text" not in content_type:
        return fail(f"Unsupported content type {content_type!r} (expected a web page)")

    soup = BeautifulSoup(r.content, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "form", "noscript"]):
        tag.decompose()

    title = soup.title.get_text(strip=True) if soup.title else ""
    text = re.sub(r"\s+", " ", soup.get_text(separator=" ")).strip()

    if len(text) < 200:
        return fail(f"Page had almost no readable text ({len(text)} chars). It may need JavaScript.")

    truncated = len(text) > max_chars
    return ok({
        "url": url,
        "title": title,
        "text": text[:max_chars],
        "truncated": truncated,
    })