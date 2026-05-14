from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from src.modules.logger import get_logger

logger = get_logger("image_review_manager")


class ImageReviewManager:
    """Stores approve/reject decisions for generated images."""

    def __init__(self, path: str | Path = "artifacts/media/image_review_log.json") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def approve(
        self,
        *,
        run_id: str,
        image_path: str = "",
        reviewer: str = "telegram",
        notes: str = "",
    ) -> dict[str, Any]:
        return self._record(
            run_id=run_id,
            image_path=image_path,
            decision="approved",
            reviewer=reviewer,
            notes=notes,
        )

    def reject(
        self,
        *,
        run_id: str,
        image_path: str = "",
        reviewer: str = "telegram",
        reason: str = "",
    ) -> dict[str, Any]:
        return self._record(
            run_id=run_id,
            image_path=image_path,
            decision="rejected",
            reviewer=reviewer,
            notes=reason,
        )

    def latest(self, limit: int = 20) -> list[dict[str, Any]]:
        return self.load()[-limit:]

    def load(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []

        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _record(
        self,
        *,
        run_id: str,
        image_path: str,
        decision: str,
        reviewer: str,
        notes: str,
    ) -> dict[str, Any]:
        entry = {
            "run_id": run_id,
            "image_path": image_path,
            "decision": decision,
            "reviewer": reviewer,
            "notes": notes,
            "created_at": datetime.utcnow().isoformat(),
        }

        data = self.load()
        data.append(entry)

        self.path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )

        logger.info(f"Image review recorded: run_id={run_id} decision={decision}")

        return {
            "success": True,
            "entry": entry,
        }