"""Append-only evidence, one JSON object per event."""
import json
from datetime import datetime, timezone
from pathlib import Path


class RunLogger:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def event(self, event, **details):
        record = {"timestamp": datetime.now(timezone.utc).isoformat(), "event": event, **details}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, default=str) + "\n")
        print(f"[{event}] {details.get('role', details.get('tool', 'orchestrator'))}", flush=True)
