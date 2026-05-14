"""Artifact storage module for the Egypt Daily Trend Automation System.

Stores all generated assets, prompts, trend data, and run history
with organized directory structure and metadata tracking.
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from src.modules.logger import get_logger

logger = get_logger("artifact_store")


class ArtifactStore:
    """Manages persistent storage of all pipeline artifacts.

    Directory structure:
        artifacts/
        ├── runs/
        │   └── {run_id}/
        │       ├── run_meta.json
        │       ├── trend_data.json
        │       ├── scored_trends.json
        │       ├── content_package.json
        │       ├── safety_report.json
        │       ├── image/
        │       │   ├── final.png
        │       │   └── attempts/
        │       ├── video/
        │       │   ├── final.mp4
        │       │   └── attempts/
        │       └── delivery_report.json
        ├── images/         (latest/best images)
        ├── videos/         (latest/best videos)
        └── reports/        (summary reports)
    """

    def __init__(self, base_path: str = "./artifacts") -> None:
        self.base_path = Path(base_path)
        self._ensure_directories()

    def _ensure_directories(self) -> None:
        """Create required directory structure."""
        dirs = [
            self.base_path,
            self.base_path / "runs",
            self.base_path / "images",
            self.base_path / "videos",
            self.base_path / "reports",
            self.base_path / "trend_data",
        ]
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)

    def create_run_directory(self, run_id: str) -> Path:
        """Create a directory for a new pipeline run.

        Args:
            run_id: Unique run identifier.

        Returns:
            Path to the run directory.
        """
        run_dir = self.base_path / "runs" / run_id
        sub_dirs = ["image", "image/attempts", "video", "video/attempts"]
        for sub in sub_dirs:
            (run_dir / sub).mkdir(parents=True, exist_ok=True)

        logger.info(f"Created run directory: {run_dir}")
        return run_dir

    def get_run_directory(self, run_id: str) -> Path:
        """Get the directory for an existing run."""
        return self.base_path / "runs" / run_id

    def save_json(
        self, run_id: str, filename: str, data: Any, sub_dir: str = ""
    ) -> Path:
        """Save JSON data to a run directory.

        Args:
            run_id: Run identifier.
            filename: Filename (e.g., 'trend_data.json').
            data: Data to serialize.
            sub_dir: Optional subdirectory within the run dir.

        Returns:
            Path to the saved file.
        """
        run_dir = self.get_run_directory(run_id)
        if sub_dir:
            target_dir = run_dir / sub_dir
            target_dir.mkdir(parents=True, exist_ok=True)
        else:
            target_dir = run_dir

        file_path = target_dir / filename

        # Handle Pydantic models
        if hasattr(data, "model_dump"):
            serializable = data.model_dump()
        elif isinstance(data, list) and data and hasattr(data[0], "model_dump"):
            serializable = [item.model_dump() for item in data]
        else:
            serializable = data

        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(serializable, f, ensure_ascii=False, indent=2, default=str)

        logger.debug(f"Saved artifact: {file_path}")
        return file_path

    def load_json(self, run_id: str, filename: str, sub_dir: str = "") -> Any:
        """Load JSON data from a run directory.

        Args:
            run_id: Run identifier.
            filename: Filename to load.
            sub_dir: Optional subdirectory.

        Returns:
            Parsed JSON data.
        """
        run_dir = self.get_run_directory(run_id)
        if sub_dir:
            file_path = run_dir / sub_dir / filename
        else:
            file_path = run_dir / filename

        if not file_path.exists():
            logger.warning(f"Artifact not found: {file_path}")
            return None

        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def save_file(
        self, run_id: str, filename: str, content: bytes, sub_dir: str = ""
    ) -> Path:
        """Save a binary file to a run directory.

        Args:
            run_id: Run identifier.
            filename: Target filename.
            content: Binary content.
            sub_dir: Optional subdirectory.

        Returns:
            Path to saved file.
        """
        run_dir = self.get_run_directory(run_id)
        if sub_dir:
            target_dir = run_dir / sub_dir
            target_dir.mkdir(parents=True, exist_ok=True)
        else:
            target_dir = run_dir

        file_path = target_dir / filename
        with open(file_path, "wb") as f:
            f.write(content)

        logger.debug(f"Saved file artifact: {file_path} ({len(content)} bytes)")
        return file_path

    def copy_to_latest(self, source: Path, asset_type: str) -> Path:
        """Copy an asset to the 'latest' collection.

        Args:
            source: Source file path.
            asset_type: 'image' or 'video'.

        Returns:
            Path to the copy in the latest directory.
        """
        if asset_type == "image":
            dest_dir = self.base_path / "images"
        elif asset_type == "video":
            dest_dir = self.base_path / "videos"
        else:
            dest_dir = self.base_path / "reports"

        dest_dir.mkdir(parents=True, exist_ok=True)

        date_str = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        dest_file = dest_dir / f"{date_str}_{source.name}"
        shutil.copy2(source, dest_file)

        # Also maintain a 'latest' symlink/copy
        latest_file = dest_dir / f"latest{source.suffix}"
        if latest_file.exists():
            latest_file.unlink()
        shutil.copy2(source, latest_file)

        logger.info(f"Copied {asset_type} to latest: {dest_file}")
        return dest_file

    def save_run_metadata(
        self, run_id: str, metadata: dict[str, Any]
    ) -> Path:
        """Save run metadata.

        Args:
            run_id: Run identifier.
            metadata: Run metadata dictionary.

        Returns:
            Path to saved metadata file.
        """
        metadata["saved_at"] = datetime.utcnow().isoformat()
        return self.save_json(run_id, "run_meta.json", metadata)

    def get_run_history(self, limit: int = 10) -> list[dict[str, Any]]:
        """Get recent run history.

        Args:
            limit: Maximum number of runs to return.

        Returns:
            List of run metadata dictionaries, newest first.
        """
        runs_dir = self.base_path / "runs"
        if not runs_dir.exists():
            return []

        runs = []
        for run_dir in sorted(runs_dir.iterdir(), reverse=True):
            if run_dir.is_dir():
                meta_file = run_dir / "run_meta.json"
                if meta_file.exists():
                    try:
                        with open(meta_file, "r", encoding="utf-8") as f:
                            runs.append(json.load(f))
                    except json.JSONDecodeError:
                        runs.append({"run_id": run_dir.name, "error": "corrupt metadata"})
                else:
                    runs.append({"run_id": run_dir.name, "status": "no metadata"})

            if len(runs) >= limit:
                break

        return runs

    def cleanup_old_runs(self, max_retention_days: int = 30) -> int:
        """Remove runs older than retention period.

        Args:
            max_retention_days: Days to keep runs.

        Returns:
            Number of runs removed.
        """
        runs_dir = self.base_path / "runs"
        if not runs_dir.exists():
            return 0

        cutoff = datetime.utcnow().timestamp() - (max_retention_days * 86400)
        removed = 0

        for run_dir in runs_dir.iterdir():
            if run_dir.is_dir() and run_dir.stat().st_mtime < cutoff:
                try:
                    shutil.rmtree(run_dir)
                    removed += 1
                    logger.info(f"Cleaned up old run: {run_dir.name}")
                except OSError as e:
                    logger.warning(f"Failed to clean up {run_dir.name}: {e}")

        return removed

    def get_artifact_path(
        self, run_id: str, artifact_type: str, filename: Optional[str] = None
    ) -> Path:
        """Get the path for a specific artifact type.

        Args:
            run_id: Run identifier.
            artifact_type: Type of artifact ('image', 'video', 'report').
            filename: Optional specific filename.

        Returns:
            Path to the artifact.
        """
        run_dir = self.get_run_directory(run_id)
        if artifact_type == "image":
            base = run_dir / "image"
        elif artifact_type == "video":
            base = run_dir / "video"
        else:
            base = run_dir

        if filename:
            return base / filename
        return base
