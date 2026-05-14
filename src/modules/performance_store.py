from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any


class PerformanceStore:

    def __init__(self):
        self.path = Path("artifacts/performance/performance_log.json")
        self.summary_path = Path("artifacts/performance/summary.json")

    def add_record(
        self,
        *,
        publish_id: str,
        run_id: str,
        platform: str,
        metrics: dict[str, Any],
        content_meta: dict[str, Any],
    ):

        record = {
            "publish_id": publish_id,
            "run_id": run_id,
            "platform": platform,
            "metrics": metrics,
            "content_meta": content_meta,
            "created_at": datetime.utcnow().isoformat(),
        }

        data = self.load_records()
        data.append(record)

        self._write(self.path, data)
        return record

    def load_records(self):

        if not self.path.exists():
            return []

        try:
            return json.loads(self.path.read_text())
        except:
            return []

    def save_summary(self, summary):

        self._write(self.summary_path, summary)

    def _write(self, path, data):

        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False))