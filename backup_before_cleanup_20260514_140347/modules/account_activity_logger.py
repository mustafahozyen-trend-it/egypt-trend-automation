from __future__ import annotations

import json
from pathlib import Path
from datetime import datetime


class AccountActivityLogger:

    def __init__(self):
        self.path = Path("artifacts/accounts/activity_log.json")

    def log(self, account, action):

        entry = {
            "username": account.get("username"),
            "platform": account.get("platform"),
            "action": action,
            "time": datetime.utcnow().isoformat(),
        }

        data = self._load()
        data.append(entry)

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2))

    def _load(self):
        if not self.path.exists():
            return []

        try:
            return json.loads(self.path.read_text())
        except:
            return []