"""Memory: what the agent has found so far, plus a trace of what it did."""


class Memory:
    def __init__(self):
        self.results = []        # search results (deduplicated by URL)
        self._seen = set()
        self.attempted = set()   # URLs already fetched or failed
        self.notes = []          # facts extracted from pages that were read
        self.trace = []          # step-by-step record, used in the final report

    def add_search(self, results):
        for r in results:
            if r["url"] not in self._seen:
                self._seen.add(r["url"])
                self.results.append(r)

    def unfetched_results(self):
        return [r for r in self.results if r["url"] not in self.attempted]

    def mark_attempted(self, url):
        self.attempted.add(url)

    def add_note(self, url, title, facts, relevance):
        self.notes.append({"url": url, "title": title, "facts": facts, "relevance": relevance})

    def record(self, step_id, action, tool_input, status, note=""):
        self.trace.append({
            "step": step_id, "action": action, "input": tool_input,
            "status": status, "note": note,
        })

    def sources(self):
        """Only pages the agent actually read. Built by code, never by the LLM."""
        return [{"title": n["title"], "url": n["url"]} for n in self.notes]

    def digest(self, max_chars=8000):
        """Compact text summary of everything gathered, for LLM prompts."""
        parts = []
        if self.notes:
            parts.append("FACTS FROM PAGES READ:")
            for n in self.notes:
                parts.append(f"- Source: {n['title']} ({n['url']})")
                for f in n["facts"]:
                    parts.append(f"    * {f}")
        if self.results:
            parts.append("\nSEARCH SNIPPETS:")
            for r in self.results[:12]:
                parts.append(f"- {r['title']}: {r['snippet'][:200]}")
        return "\n".join(parts)[:max_chars] or "(nothing gathered yet)"