"""Simple append-only audit trail. Writes one JSON object per line to a file
so every remediation action taken is recorded, independent of pod logs
(which are ephemeral). Mount a PersistentVolume at AUDIT_LOG_PATH in
production; defaults to a local file for dev."""

import json
import os
import threading
from datetime import datetime, timezone

AUDIT_LOG_PATH = os.environ.get("AUDIT_LOG_PATH", "/var/log/detector/audit.jsonl")

_lock = threading.Lock()


def record(entry: dict) -> None:
    # Ensure every entry has a timestamp, regardless of whether the caller
    # already set one (e.g. Remediator's action results do; the plain
    # log_only path in app.py doesn't) - the dashboard sorts/displays by
    # this field, so it must never be missing.
    entry = {"timestamp": datetime.now(timezone.utc).isoformat(), **entry}
    os.makedirs(os.path.dirname(AUDIT_LOG_PATH), exist_ok=True)
    with _lock:
        with open(AUDIT_LOG_PATH, "a") as f:
            f.write(json.dumps(entry) + "\n")


def read_all(limit: int = 200) -> list:
    if not os.path.exists(AUDIT_LOG_PATH):
        return []
    with open(AUDIT_LOG_PATH) as f:
        lines = f.readlines()[-limit:]
    return [json.loads(line) for line in lines]
