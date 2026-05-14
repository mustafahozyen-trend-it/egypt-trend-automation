from __future__ import annotations
from datetime import datetime
from typing import Any
from src.modules.logger import get_logger

logger = get_logger("error_handler")


class ErrorHandler:

    def build(self, stage: str, error: Exception | str):

        message = str(error)

        payload = {
            "stage": stage,
            "message": message,
            "time": datetime.utcnow().isoformat(),
            "recoverable": self.is_recoverable(message),
            "action": self.suggest(message),
        }

        logger.error(f"[{stage}] {message}")
        return payload

    def is_recoverable(self, msg: str) -> bool:

        keywords = ["json", "validation", "timeout", "retry"]

        return any(k in msg.lower() for k in keywords)

    def suggest(self, msg: str) -> str:

        msg = msg.lower()

        if "validation" in msg:
            return "fix_output_format"

        if "json" in msg:
            return "retry_json"

        if "timeout" in msg:
            return "retry"

        return "manual_review"