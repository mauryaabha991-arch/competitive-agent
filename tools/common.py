"""Shared helpers for all tools.

Every tool returns the same shape, so the executor can check success uniformly:
    {"ok": True,  "data": ..., "error": None}
    {"ok": False, "data": None, "error": "what went wrong"}
"""

# --- Failure injection (used to demonstrate error recovery) ---------------
# Example: inject_failure("web_search", times=1) makes the next web_search
# call fail once with a timeout, as if the network had dropped.
_INJECTED = {}


def inject_failure(tool_name, times=1):
    _INJECTED[tool_name] = times


def maybe_fail(tool_name):
    """Called at the start of a tool. Raises a fake timeout if one is queued."""
    remaining = _INJECTED.get(tool_name, 0)
    if remaining > 0:
        _INJECTED[tool_name] = remaining - 1
        raise TimeoutError(f"[injected failure] {tool_name} timed out")


def ok(data):
    return {"ok": True, "data": data, "error": None}


def fail(error):
    return {"ok": False, "data": None, "error": str(error)}