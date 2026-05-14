from __future__ import annotations

import json
from pathlib import Path


class PublishingQueue:

    def __init__(self):
        self.path = Path("artifacts/publishing_queue.json")

    def add(self, item):

        data = self._load()
        data.append(item)
        self._save(data)

        return item

    def list_pending(self):

        return [i for i in self._load() if i.get("status") == "pending_review"]

    def approve(self, publish_id):

        data = self._load()

        for item in data:
            if item["publish_id"] == publish_id:
                item["human_approved"] = True
                item["status"] = "approved"

        self._save(data)
        return {"success": True}

    def _load(self):

        if not self.path.exists():
            return []

        try:
            return json.loads(self.path.read_text())
        except:
            return []

    def _save(self, data):

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2, ensure_ascii=False))