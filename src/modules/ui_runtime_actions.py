from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
RUNS_DIR = ROOT / "artifacts" / "runs"
REPORTS_DIR = ROOT / "artifacts" / "reports"
STATE_DIR = ROOT / "artifacts" / "ui_state"


def read_json(path: Path) -> Any:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )


def get_latest_run_dir() -> Path | None:
    if not RUNS_DIR.exists():
        return None

    runs = [item for item in RUNS_DIR.iterdir() if item.is_dir()]
    if not runs:
        return None

    return sorted(runs, key=lambda p: p.stat().st_mtime, reverse=True)[0]


def save_current_state(action: str = "save", run_id: str | None = None) -> Path:
    run_dir = RUNS_DIR / run_id if run_id else get_latest_run_dir()

    if run_dir is None or not run_dir.exists():
        payload = {
            "action": action,
            "saved_at": datetime.now().isoformat(),
            "status": "no_run_found",
        }
    else:
        payload = {
            "action": action,
            "saved_at": datetime.now().isoformat(),
            "run_id": run_dir.name,
            "formatted_output": read_json(run_dir / "formatted_publish_output.json"),
            "publish_item": read_json(run_dir / "publish_item.json"),
            "run_result": read_json(run_dir / "run_result.json"),
            "run_meta": read_json(run_dir / "run_meta.json"),
            "state": read_json(run_dir / "state.json"),
        }

    output_path = STATE_DIR / "latest_ui_save.json"
    write_json(output_path, payload)

    report_path = REPORTS_DIR / "latest_saved_output.json"
    write_json(report_path, payload)

    return output_path


def save_close_marker() -> Path:
    marker = {
        "action": "save_and_close",
        "closed_at": datetime.now().isoformat(),
        "message": "UI close requested after saving current state.",
    }

    output_path = STATE_DIR / "close_marker.json"
    write_json(output_path, marker)
    return output_path
