"""Run state storage module."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class StateStore:
    def __init__(self, base_dir: str = "artifacts/runs") -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _make_json_safe(self, data: Any) -> Any:
        if hasattr(data, "model_dump"):
            return self._make_json_safe(data.model_dump())

        if isinstance(data, dict):
            return {str(k): self._make_json_safe(v) for k, v in data.items()}

        if isinstance(data, list):
            return [self._make_json_safe(item) for item in data]

        if isinstance(data, tuple):
            return [self._make_json_safe(item) for item in data]

        if isinstance(data, datetime):
            return data.isoformat()

        if isinstance(data, Path):
            return str(data)

        return data

    def create_run_state(self, run_id: str) -> dict[str, Any]:
        state = {
            "run_id": run_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "current_stage": "created",
            "stages": {},
            "decision": {},
            "cost": {},
            "errors": [],
            "warnings": [],
        }
        self.save(run_id, state)
        return state

    def path(self, run_id: str) -> Path:
        run_dir = self.base_dir / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        return run_dir / "state.json"

    def load(self, run_id: str) -> dict[str, Any]:
        path = self.path(run_id)

        if not path.exists():
            return self.create_run_state(run_id)

        return json.loads(path.read_text(encoding="utf-8"))

    def save(self, run_id: str, state: dict[str, Any]) -> None:
        safe_state = self._make_json_safe(state)
        self.path(run_id).write_text(
            json.dumps(safe_state, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )

    def update_stage(self, run_id: str, stage: str, data: dict[str, Any]) -> dict[str, Any]:
        state = self.load(run_id)
        state["current_stage"] = stage
        state["stages"][stage] = {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "data": self._make_json_safe(data),
        }
        self.save(run_id, state)
        return state

    def add_warning(self, run_id: str, message: str) -> None:
        state = self.load(run_id)
        state.setdefault("warnings", []).append(message)
        self.save(run_id, state)

    def add_error(self, run_id: str, message: str) -> None:
        state = self.load(run_id)
        state.setdefault("errors", []).append(message)
        self.save(run_id, state)