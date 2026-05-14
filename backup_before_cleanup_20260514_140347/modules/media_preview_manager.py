from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.modules.image_delivery import ImageDelivery
from src.modules.logger import get_logger
from src.modules.preview_builder import PreviewBuilder

logger = get_logger("media_preview_manager")


class MediaPreviewManager:
    """Builds previews from latest run artifacts.

    Useful for:
    - /preview
    - /preview last
    - /preview run <run_id>
    - /image review
    """

    def __init__(self, runs_dir: str | Path = "artifacts/runs") -> None:
        self.runs_dir = Path(runs_dir)
        self.preview_builder = PreviewBuilder()
        self.image_delivery = ImageDelivery()

    def latest_run_preview(self) -> dict[str, Any]:
        latest = self._latest_run_dir()

        if not latest:
            return {
                "success": False,
                "error": "no run directory found",
            }

        return self.run_preview(latest.name)

    def run_preview(self, run_id: str) -> dict[str, Any]:
        run_dir = self.runs_dir / run_id

        if not run_dir.exists():
            return {
                "success": False,
                "error": f"run not found: {run_id}",
            }

        content_package = self._load_json(run_dir / "content_package.json")
        decision = self._load_json(run_dir / "decision.json")

        if not isinstance(content_package, dict):
            content_package = {}

        if not isinstance(decision, dict):
            decision = {}

        image_path = self._find_image_path(run_id, run_dir)

        preview = self.preview_builder.build_last_run_preview(
            run_id=run_id,
            content_package=content_package,
            image_path=image_path,
            decision=decision,
        )

        preview["success"] = True
        return preview

    def image_review_preview(self, run_id: str | None = None) -> dict[str, Any]:
        if run_id:
            run_dir = self.runs_dir / run_id
        else:
            run_dir = self._latest_run_dir()

        if not run_dir:
            return {
                "success": False,
                "error": "no run directory found",
            }

        if not run_dir.exists():
            return {
                "success": False,
                "error": f"run not found: {run_dir.name}",
            }

        actual_run_id = run_dir.name

        content_package = self._load_json(run_dir / "content_package.json")
        decision = self._load_json(run_dir / "decision.json")

        if not isinstance(content_package, dict):
            content_package = {}

        if not isinstance(decision, dict):
            decision = {}

        image_path = self._find_image_path(actual_run_id, run_dir)
        prompt = str(content_package.get("image_prompt", ""))

        preview = self.preview_builder.build_image_review_preview(
            run_id=actual_run_id,
            image_path=image_path,
            prompt=prompt,
            decision=decision,
        )

        preview["success"] = True
        return preview

    def _latest_run_dir(self) -> Path | None:
        if not self.runs_dir.exists():
            return None

        dirs = [path for path in self.runs_dir.iterdir() if path.is_dir()]

        if not dirs:
            return None

        return max(dirs, key=lambda path: path.stat().st_mtime)

    def _load_json(self, path: Path) -> Any:
        if not path.exists():
            return None

        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None

    def _find_image_path(self, run_id: str, run_dir: Path) -> str:
        media_item = self.image_delivery.image_for_run(run_id)

        if media_item and media_item.get("file_path"):
            return str(media_item["file_path"])

        possible_files = [
            run_dir / "image.png",
            run_dir / "generated_image.png",
            Path("artifacts/images/latest.png"),
        ]

        for path in possible_files:
            if path.exists():
                return str(path)

        return ""