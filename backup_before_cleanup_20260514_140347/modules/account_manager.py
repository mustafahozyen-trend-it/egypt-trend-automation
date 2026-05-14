from __future__ import annotations

from datetime import datetime
from typing import Any
from src.modules.account_store import AccountStore


class AccountManager:

    def __init__(self):
        self.store = AccountStore()

    def register_account(self, *, platform: str, username: str):

        account = {
            "platform": platform,
            "username": username,
            "status": "active",
            "created_at": datetime.utcnow().isoformat(),
            "health_score": 1.0,
            "posts_today": 0,
        }

        return self.store.add_account(account)

    def get_available_account(self, platform: str):

        accounts = self.store.list_accounts()

        for acc in accounts:
            if acc["platform"] == platform and acc["status"] == "active":
                if acc.get("posts_today", 0) < 3:
                    return acc

        return None