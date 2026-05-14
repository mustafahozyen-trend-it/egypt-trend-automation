"""Scheduler module for daily cron execution.

Handles daily scheduling, manual triggers, and dry-run mode.
"""

from __future__ import annotations

import asyncio
import signal
import sys
from datetime import datetime
from typing import Any, Callable, Coroutine, Optional

from src.modules.config_manager import get_config
from src.modules.logger import get_logger

logger = get_logger("scheduler")


class Scheduler:
    """Daily task scheduler with cron-like scheduling.

    Features:
    - Configurable daily execution time
    - Timezone-aware scheduling
    - Manual trigger support
    - Dry-run mode
    - Graceful shutdown handling
    """

    def __init__(
        self,
        task: Callable[..., Coroutine[Any, Any, Any]],
    ) -> None:
        """Initialize the scheduler.

        Args:
            task: Async callable to execute on schedule.
        """
        self.config = get_config()
        self.task = task
        self.cron_expression = self.config.get("schedule.cron", "0 8 * * *")
        self.timezone_str = self.config.get("schedule.timezone", "Africa/Cairo")
        self.enabled = self.config.get("schedule.enabled", True)
        self._running = False
        self._shutdown_event = asyncio.Event()

    def _parse_cron_hour_minute(self) -> tuple[int, int]:
        """Parse hour and minute from cron expression.

        Supports simple daily cron: 'M H * * *'
        """
        parts = self.cron_expression.strip().split()
        if len(parts) >= 2:
            try:
                minute = int(parts[0])
                hour = int(parts[1])
                return hour, minute
            except ValueError:
                pass
        return 8, 0  # Default: 8:00 AM

    def _get_next_run_time(self) -> datetime:
        """Calculate the next scheduled run time."""
        try:
            from zoneinfo import ZoneInfo
            tz = ZoneInfo(self.timezone_str)
        except ImportError:
            # Fallback for older Python
            import pytz
            tz = pytz.timezone(self.timezone_str)

        hour, minute = self._parse_cron_hour_minute()

        now = datetime.now(tz)
        next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)

        # If the time has passed today, schedule for tomorrow
        if next_run <= now:
            from datetime import timedelta
            next_run += timedelta(days=1)

        return next_run

    def _seconds_until(self, target: datetime) -> float:
        """Calculate seconds until a target datetime."""
        try:
            from zoneinfo import ZoneInfo
            tz = ZoneInfo(self.timezone_str)
        except ImportError:
            import pytz
            tz = pytz.timezone(self.timezone_str)

        now = datetime.now(tz)
        delta = (target - now).total_seconds()
        return max(delta, 0)

    async def run_once(self, dry_run: bool = False) -> Any:
        """Execute the task once immediately.

        Args:
            dry_run: If True, run in dry-run mode.

        Returns:
            Task result.
        """
        logger.info(
            f"Executing task {'(DRY RUN)' if dry_run else '(MANUAL TRIGGER)'}..."
        )

        try:
            result = await self.task(dry_run=dry_run)
            logger.info("Task execution completed successfully")
            return result
        except Exception as e:
            logger.error(f"Task execution failed: {e}", exc_info=True)
            raise

    async def run_scheduled(self) -> None:
        """Run the task on the configured schedule.

        Runs continuously until stopped.
        """
        if not self.enabled:
            logger.info("Scheduler is disabled in config")
            return

        self._running = True
        self._setup_signal_handlers()

        logger.info(
            f"Scheduler started. Schedule: {self.cron_expression} "
            f"({self.timezone_str})"
        )

        while self._running and not self._shutdown_event.is_set():
            next_run = self._get_next_run_time()
            wait_seconds = self._seconds_until(next_run)

            logger.info(
                f"Next run at: {next_run.isoformat()} "
                f"(in {wait_seconds/3600:.1f} hours)"
            )

            # Wait until next run time or shutdown
            try:
                await asyncio.wait_for(
                    self._shutdown_event.wait(),
                    timeout=wait_seconds,
                )
                # If we get here, shutdown was requested
                logger.info("Shutdown requested, stopping scheduler")
                break
            except asyncio.TimeoutError:
                # Timeout means it's time to run
                pass

            if self._running and not self._shutdown_event.is_set():
                logger.info("Scheduled execution starting...")
                try:
                    await self.task(dry_run=False)
                    logger.info("Scheduled execution completed")
                except Exception as e:
                    logger.error(
                        f"Scheduled execution failed: {e}", exc_info=True
                    )
                    # Don't crash the scheduler on task failure

    def stop(self) -> None:
        """Stop the scheduler gracefully."""
        logger.info("Stopping scheduler...")
        self._running = False
        self._shutdown_event.set()

    def _setup_signal_handlers(self) -> None:
        """Set up signal handlers for graceful shutdown."""
        try:
            loop = asyncio.get_running_loop()
            for sig in (signal.SIGINT, signal.SIGTERM):
                loop.add_signal_handler(sig, self.stop)
        except (NotImplementedError, AttributeError):
            # Windows doesn't support add_signal_handler
            pass

    def get_status(self) -> dict[str, Any]:
        """Get scheduler status information."""
        next_run = self._get_next_run_time()
        wait_seconds = self._seconds_until(next_run)

        return {
            "enabled": self.enabled,
            "cron": self.cron_expression,
            "timezone": self.timezone_str,
            "running": self._running,
            "next_run": next_run.isoformat(),
            "hours_until_next": round(wait_seconds / 3600, 2),
        }
