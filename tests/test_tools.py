from tools import fetch, search
from tools.common import inject_failure
from tools.fetch import fetch_page
from tools.search import web_search


class FakeResponse:
    def __init__(self, status=200, html="", content_type="text/html"):
        self.status_code = status
        self.headers = {"Content-Type": content_type}
        self.text = html
        self.content = html.encode()


def test_fetch_rejects_invalid_url():
    result = fetch_page("not-a-url")
    assert result["ok"] is False
    assert "Invalid URL" in result["error"]


def test_search_rejects_empty_query():
    assert web_search("  ")["ok"] is False


def test_injected_failure_happens_once(monkeypatch):
    class FakeDDGS:
        def __init__(self, *args, **kwargs):
            pass

        def text(self, query, max_results=6):
            return [{"title": "T", "href": "https://example.com", "body": "snippet"}]

    monkeypatch.setattr(search, "DDGS", FakeDDGS)
    inject_failure("web_search", times=1)
    assert web_search("notion")["ok"] is False   # injected timeout
    assert web_search("notion")["ok"] is True    # recovers on the next call


def test_fetch_reports_http_errors(monkeypatch):
    monkeypatch.setattr(fetch.requests, "get", lambda *a, **k: FakeResponse(status=404))
    result = fetch_page("https://example.com/missing")
    assert result["ok"] is False
    assert "404" in result["error"]


def test_fetch_extracts_clean_text(monkeypatch):
    html = ("<html><head><title>Hi</title></head><body><script>bad()</script>"
            "<p>" + "word " * 100 + "</p></body></html>")
    monkeypatch.setattr(fetch.requests, "get", lambda *a, **k: FakeResponse(html=html))
    result = fetch_page("https://example.com")
    assert result["ok"] is True
    assert result["data"]["title"] == "Hi"
    assert "bad()" not in result["data"]["text"]