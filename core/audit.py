"""Audit log: every agent action is written to logs/audit.jsonl (one JSON per line).
Responsible AI: anyone can later check what the AI did, which data it read and what a human approved."""
import json
import os
from datetime import datetime
from pathlib import Path

LOG_FILE = Path(__file__).resolve().parents[1] / os.getenv("AUDIT_LOG", "logs/audit.jsonl")


def log(event: str, **data):
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        row = {"time": datetime.now().isoformat(timespec="seconds"), "event": event, **data}
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, default=str) + "\n")
    except OSError:
        pass   # logging must never break the app


def read(last=200) -> list:
    if not LOG_FILE.exists():
        return []
    rows = []
    for line in reversed(LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()[-last:]):
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:   # a half-written line (e.g. app closed while writing) is skipped
            continue
    return rows
