from agent.memory import Memory


def test_search_results_are_deduplicated():
    m = Memory()
    r = {"title": "T", "url": "https://a.com", "snippet": "s"}
    m.add_search([r, r])
    assert len(m.results) == 1


def test_attempted_pages_are_not_offered_again():
    m = Memory()
    m.add_search([{"title": "T", "url": "https://a.com", "snippet": "s"}])
    m.mark_attempted("https://a.com")
    assert m.unfetched_results() == []


def test_sources_only_include_pages_actually_read():
    m = Memory()
    m.add_search([{"title": "Search only", "url": "https://a.com", "snippet": "s"}])
    m.add_note("https://b.com", "Read page", ["fact"], "high")
    assert m.sources() == [{"title": "Read page", "url": "https://b.com"}]