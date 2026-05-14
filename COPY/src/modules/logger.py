"""Structured logging module for the Egypt Daily Trend Automation System.

Provides per-run logging with run IDs, structured JSON output,
and file rotation.
"""

from __future__ import annotations

import json
import logging
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Optional


class RunContext:
    """Thread-safe run context for tracking current pipeline run."""

    _current_run_id: Optional[str] = None
    _run_start: Optional[datetime] = None

    @classmethod
    def start_run(cls, run_id: Optional[str] = None) -> str:
        """Start a new run context.

        Args:
            run_id: Optional run ID. Auto-generated if not provided.

        Returns:
            The run ID.
        """
        cls._current_run_id = run_id or str(uuid.uuid4())[:12]
        cls._run_start = datetime.utcnow()
        return cls._current_run_id

    @classmethod
    def get_run_id(cls) -> str:
        """Get current run ID or 'no-run'."""
        return cls._current_run_id or "no-run"

    @classmethod
    def end_run(cls) -> None:
        """End the current run context."""
        cls._current_run_id = None
        cls._run_start = None


class StructuredFormatter(logging.Formatter):
    """JSON-structured log formatter."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "run_id": RunContext.get_run_id(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "message": record.getMessage(),
        }

        # Include extra fields
        if hasattr(record, "extra_data"):
            log_entry["data"] = record.extra_data

        # Include exception info
        if record.exc_info and record.exc_info[1]:
            log_entry["exception"] = {
                "type": type(record.exc_info[1]).__name__,
                "message": str(record.exc_info[1]),
            }

        return json.dumps(log_entry, ensure_ascii=False, default=str)


class HumanFormatter(logging.Formatter):
    """Human-readable log formatter for console output."""

    COLORS = {
        "DEBUG": "\033[36m",     # Cyan
        "INFO": "\033[32m",      # Green
        "WARNING": "\033[33m",   # Yellow
        "ERROR": "\033[31m",     # Red
        "CRITICAL": "\033[35m",  # Magenta
    }
    RESET = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:
        color = self.COLORS.get(record.levelname, "")
        run_id = RunContext.get_run_id()
        timestamp = datetime.utcnow().strftime("%H:%M:%S")
        return (
            f"{color}[{timestamp}] [{record.levelname:>8}] "
            f"[{run_id}] [{record.module}] "
            f"{record.getMessage()}{self.RESET}"
        )


def setup_logging(
    level: str = "INFO",
    log_dir: str = "./logs",
    structured: bool = True,
    file_logging: bool = True,
    run_id: Optional[str] = None,
) -> logging.Logger:
    """Set up the logging system.

    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL).
        log_dir: Directory for log files.
        structured: Use JSON structured logging for file output.
        file_logging: Enable file logging.
        run_id: Optional run ID for this session.

    Returns:
        Root logger configured for the application.
    """
    # Start run context
    if run_id:
        RunContext.start_run(run_id)

    root_logger = logging.getLogger("egypt_trends")
    root_logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Clear existing handlers
    root_logger.handlers.clear()

    # Console handler with human-readable format
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(HumanFormatter())
    console_handler.setLevel(getattr(logging, level.upper(), logging.INFO))
    root_logger.addHandler(console_handler)

    # File handler
    if file_logging:
        log_path = Path(log_dir)
        log_path.mkdir(parents=True, exist_ok=True)

        # Main log file
        date_str = datetime.utcnow().strftime("%Y-%m-%d")
        run_suffix = f"_{RunContext.get_run_id()}" if RunContext.get_run_id() != "no-run" else ""
        log_file = log_path / f"run_{date_str}{run_suffix}.log"

        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        if structured:
            file_handler.setFormatter(StructuredFormatter())
        else:
            file_handler.setFormatter(
                logging.Formatter(
                    "%(asctime)s [%(levelname)s] [%(name)s.%(funcName)s:%(lineno)d] %(message)s"
                )
            )
        file_handler.setLevel(logging.DEBUG)
        root_logger.addHandler(file_handler)

        # Cleanup old log files
        _cleanup_old_logs(log_path, max_files=30)

    return root_logger


def _cleanup_old_logs(log_dir: Path, max_files: int = 30) -> None:
    """Remove old log files beyond max_files count."""
    log_files = sorted(log_dir.glob("run_*.log"), key=lambda p: p.stat().st_mtime)
    while len(log_files) > max_files:
        oldest = log_files.pop(0)
        try:
            oldest.unlink()
        except OSError:
            pass


def get_logger(name: str) -> logging.Logger:
    """Get a named logger under the application root.

    Args:
        name: Logger name (typically module name).

    Returns:
        Logger instance.
    """
    return logging.getLogger(f"egypt_trends.{name}")


def log_with_data(
    logger: logging.Logger,
    level: int,
    message: str,
    data: Optional[dict[str, Any]] = None,
) -> None:
    """Log a message with additional structured data.

    Args:
        logger: Logger instance.
        level: Log level.
        message: Log message.
        data: Additional data to include in structured output.
    """
    record = logger.makeRecord(
        logger.name, level, "", 0, message, (), None
    )
    if data:
        record.extra_data = data  # type: ignore
    logger.handle(record)
