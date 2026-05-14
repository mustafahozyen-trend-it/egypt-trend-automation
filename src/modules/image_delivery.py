from __future__ import annotations

from pathlib import Path
from typing import Any

from src.modules.logger import get_logger
from src.modules.media_store import MediaStore

logger = get_logger("image_delivery")


class ImageDelivery:
    """Prepares image assets for preview and publishing workflows."""

    def __init__(self) -> None:
        self.media_store = MediaStore()

    def register_generated_image(
        self,
        *,
        image_path: str | Path,
        run_id: str,
        publish_id: str = "",
        label: str = "generated_image",
    ) -> dict[str, Any]:
        result = self.media_store.register_file(
            source_path=image_path,
            run_id=run_id,
            publish_id=publish_id,
            media_type="image",
            label=label,
        )

        if result.get("success"):
            logger.info(f"Generated image registered for run_id={run_id}")
        else:
            logger.warning(f"Failed to register generated image: {result.get('error')}")

        return result

    def latest_image(self) -> dict[str, Any] | None:
        return self.media_store.latest("image")

    def image_for_run(self, run_id: str) -> dict[str, Any] | None:
        items = [
            item for item in self.media_store.by_run(run_id)
            if item.get("media_type") == "image"
        ]

        if not items:
            return None

        return items[-1]

    def validate_image_path(self, image_path: str | Path) -> dict[str, Any]:
        path = Path(image_path)

        if not path.exists():
            return {
                "valid": False,
                "reason": "image_file_not_found",
                "path": str(path),
            }

        if path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
            return {
                "valid": False,
                "reason": "unsupported_image_format",
                "path": str(path),
            }

        if path.stat().st_size <= 0:
            return {
                "valid": False,
                "reason": "empty_image_file",
                "path": str(path),
            }

        return {
            "valid": True,
            "reason": "",
            "path": str(path),
            "size_bytes": path.stat().st_size,
        }