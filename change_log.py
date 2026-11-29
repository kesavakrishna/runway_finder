"""
The change log: an append-only record of every decision that changes how the project behaves.
Anyone can see what changed, when, by whom and why, in the app's Review tab or in change_log.jsonl.

WHAT GETS LOGGED
  feedback          a reviewer flagged a sentence in the site report        (feedback_loop.py)
  lesson proposed   the LLM proposed a lesson for a mistake no check caught  (feedback_loop.py)
  lesson approved   an engineer's yes: the report writer's rules changed     (feedback_loop.py)
  lesson rejected   an engineer's no                                         (feedback_loop.py)
  eval              a measurement of the report writer, e.g. before and after a lesson (eval_report.py)
  note              anything else worth recording:  python change_log.py "<what changed and why>"

WHY A FILE AND NOT A DATABASE
  One JSON object per line, only ever added to, never edited. In git, each new decision shows up as one
  readable added line, so the log's own history can't be quietly rewritten. Git's history already
  records changes to the code; this records decisions, which git can't see.
"""

import json
import os
import sys
from datetime import datetime

LOG_FILE = "change_log.jsonl"


def record(kind, summary, details=None, by="engineer", path=None):
    """Add one entry. `path` defaults to LOG_FILE (read at call time, so tests can point it elsewhere)."""
    entry = {"time": datetime.now().strftime("%Y-%m-%d %H:%M"), "kind": kind, "by": by,
             "summary": summary, "details": details or {}}
    with open(path or LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    return entry


def entries(path=None):
    """Every entry, oldest first ([] if nothing has been logged yet)."""
    path = path or LOG_FILE
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit('Usage: python change_log.py "<what changed and why>"')
    print(record("note", " ".join(sys.argv[1:]))["summary"])
