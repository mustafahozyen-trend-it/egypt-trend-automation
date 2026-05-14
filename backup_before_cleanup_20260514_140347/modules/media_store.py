from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from src.modules.logger import get_logger

logger = get_logger("media_store")


class MediaStore:
    """Stores and indexes generated media files."""

    def __init__(self, base_dir: str | Path = "artifacts/media") -> None:
        self.base_dir = Path(base_dir)
        self.images_dir = self.base_dir / "images"
        self.videos_dir = self.base_dir / "videos"
        self.previews_dir = self.base_dir / "previews"
        self.index_path = self.base_dir / "media_index.json"

        self.images_dir.mkdir(parents=True, exist_ok=True)
        self.videos_dir.mkdir(parents=True, exist_ok=True)
        self.previews_dir.mkdir(parents=True, exist_ok=True)

    def register_file(
        self,
        *,
        source_path: str | Path,
        run_id: str,
        media_type: str,
        publish_id: str = "",
        label: str = "",
    ) -> dict[str, Any]:
        source = Path(source_path)

        if not source.exists():
            return {
                "success": False,
                "error": f"source file not found: {source}",
                "source_path": str(source),
            }

        media_type = media_type.lower().strip()

        if media_type not in {"image", "video", "preview"}:
            return {
                "success": False,
                "error": f"unsupported media_type: {media_type}",
            }

        target_dir = self._target_dir(media_type)
        file_hash = self._file_hash(source)
        extension = source.suffix or self._default_extension(media_type)

        safe_label = self._safe_label(label or media_type)
        filename = f"{run_id}_{safe_label}_{file_hash[:10]}{extension}"
        target_path = target_dir / filename

        shutil.copy2(source, target_path)

        item = {
            "success": True,
            "media_id": file_hash[:16],
            "run_id": run_id,
            "publish_id": publish_id,
            "media_type": media_type,
            "label": label,
            "source_path": str(source),
            "file_path": str(target_path),
            "file_hash": file_hash,
            "file_size": target_path.stat().st_size,
            "created_at": datetime.utcnow().isoformat(),
        }

        self._add_to_index(item)

        logger.info(f"Media registered: {media_type} {target_path}")
        return item

    def latest(self, media_type: str = "image") -> dict[str, Any] | None:
        media_type = media_type.lower().strip()

        items = [
            item for item in self.load_index()
            if item.get("media_type") == media_type and item.get("success")
        ]

        if not items:
            return None

        return items[-1]

    def by_run(self, run_id: str) -> list[dict[str, Any]]:
        return [
            item for item in self.load_index()
            if item.get("run_id") == run_id
        ]

    def by_publish_id(self, publish_id: str) -> list[dict[str, Any]]:
        return [
            item for item in self.load_index()
            if item.get("publish_id") == publish_id
        ]

    def load_index(self) -> list[dict[str, Any]]:
        if not self.index_path.exists():
            return []

        try:
            data = json.loads(self.index_path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _add_to_index(self, item: dict[str, Any]) -> None:
        index = self.load_index()
        index.append(item)

        self.index_path.write_text(
            json.dumps(index, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )

    def _target_dir(self, media_type: str) -> Path:
        if media_type == "video":
            return self.videos_dir

        if media_type == "preview":
            return self.previews_dir

        return self.images_dir

    def _default_extension(self, media_type: str) -> str:
        if media_type == "video":
            return ".mp4"

        return ".png"

    def _file_hash(self, path: Path) -> str:
        digest = hashlib.sha256()

        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                digest.update(chunk)

        return digest.hexdigest()

    def _safe_label(self, label: str) -> str:
        allowed = []

        for char in str(label).lower():
            if char.isalnum():
                allowed.append(char)
            elif char in {" ", "-", "_"}:
                allowed.append("_")

        cleaned = "".join(allowed).strip("_")
        return cleaned[:40] or "media"