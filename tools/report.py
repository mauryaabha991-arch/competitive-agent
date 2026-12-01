"""Tool: write_report. Saves the final report as Markdown and JSON."""
import json
import os
import re
from datetime import datetime

from tools.common import ok, fail

REPORT_DIR = "reports"


def write_report(markdown, structured, name="report"):
    """Save the report files. Returns the file paths."""
    if not markdown or not str(markdown).strip():
        return fail("Report is empty, nothing to save.")

    try:
        os.makedirs(REPORT_DIR, exist_ok=True)
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", name).strip("_").lower()[:40] or "report"
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base = os.path.join(REPORT_DIR, f"{slug}_{stamp}")

        md_path, json_path = base + ".md", base + ".json"
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(markdown)
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(structured, f, indent=2, ensure_ascii=False)
    except OSError as e:
        return fail(f"Could not write report: {e}")

    return ok({"markdown_path": md_path, "json_path": json_path})