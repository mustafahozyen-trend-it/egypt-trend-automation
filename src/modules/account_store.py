from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class AccountStore:

    def __init__(self):
        self.path = Path("artifacts/accounts/accounts.json")
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []

        try:
            return json.loads(self.path.read_text())
        except:
            return []

    def save(self, data):
        self.path.write_text(json.dumps(data, indent=2, ensure_ascii=False))

    def add_account(self, account: dict[str, Any]):
        data = self.load()
        data.append(account)
        self.save(data)
        return account

    def list_accounts(self):
        return self.load()