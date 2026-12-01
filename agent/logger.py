"""Logging setup: console output plus a full log file for every run."""
import logging
import os
from datetime import datetime

RUNS_DIR = "runs"

# Chatty third-party libraries: only show their warnings and errors.
NOISY = ["ddgs", "httpx", "httpcore", "urllib3", "primp", "rquest", "hpack"]


def setup_logging(console_level=logging.INFO):
    """Configure logging. Returns the path of this run's log file."""
    os.makedirs(RUNS_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = os.path.join(RUNS_DIR, f"run_{stamp}.log")

    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(logging.DEBUG)

    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s", "%H:%M:%S")

    console = logging.StreamHandler()
    console.setLevel(console_level)
    console.setFormatter(fmt)

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(fmt)

    root.addHandler(console)
    root.addHandler(file_handler)

    for name in NOISY:
        logging.getLogger(name).setLevel(logging.WARNING)

    return log_path