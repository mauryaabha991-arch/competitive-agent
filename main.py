"""Command-line entry point.

Usage:
    python main.py "Produce a competitive-landscape brief for Notion"
    python main.py "..." --inject-failure web_search --inject-failure fetch_page
"""
import argparse
import sys

from agent.agent import run_agent
from agent.logger import setup_logging
from tools.common import inject_failure


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Autonomous research agent")
    parser.add_argument("goal", help="High-level goal in natural language")
    parser.add_argument(
        "--inject-failure", action="append", choices=["web_search", "fetch_page"], default=[],
        help="Make the first call to this tool fail with a timeout (to demo recovery). Repeatable.",
    )
    args = parser.parse_args()

    log_path = setup_logging()
    for tool in args.inject_failure:
        inject_failure(tool, times=1)

    run_agent(args.goal)
    print(f"\nFull run log: {log_path}")


if __name__ == "__main__":
    main()