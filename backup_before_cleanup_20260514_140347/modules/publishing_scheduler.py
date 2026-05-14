from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from src.modules.logger import get_logger

logger = get_logger("publishing_scheduler")


class PublishingScheduler:
    def __init__(
        self,
        min_gap_minutes: int = 90,
        preferred_hours: list[int] | None = None,
    ) -> None:
        self.min_gap_minutes = min_gap_minutes
        self.preferred_hours = preferred_hours or [12, 15, 18, 21]

    def suggest_time(
        self,
        *,
        platform: str,
        queue: list[dict[str, Any]],
        now: datetime | None = None,
    ) -> dict[str, Any]:
        now = now or datetime.utcnow()

        latest_platform_time = self._latest_scheduled_or_published(platform, queue)
        earliest_allowed = now

        if latest_platform_time:
            earliest_allowed = max(
                earliest_allowed,
                latest_platform_time + timedelta(minutes=self.min_gap_minutes),
            )

        suggested = self._next_preferred_slot(earliest_allowed)

        result = {
            "platform": platform,
            "suggested_at": suggested.isoformat(),
            "reason": "preferred_slot_with_min_gap",
            "min_gap_minutes": self.min_gap_minutes,
        }

        logger.info(f"PublishingScheduler: {platform} -> {result['suggested_at']}")
        return result

    def _latest_scheduled_or_published(
        self,
        platform: str,
        queue: list[dict[str, Any]],
    ) -> datetime | None:
        latest: datetime | None = None

        for item in queue:
            if str(item.get("platform", "")).lower() != platform.lower():
                continue

            value = item.get("scheduled_at") or item.get("published_at") or item.get("created_at")
            if not value:
                continue

            try:
                dt = datetime.fromisoformat(str(value))
            except Exception:
                continue

            if latest is None or dt > latest:
                latest = dt

        return latest

    def _next_preferred_slot(self, earliest: datetime) -> datetime:
        base = earliest.replace(minute=0, second=0, microsecond=0)

        for day_offset in range(0, 7):
            candidate_day = base + timedelta(days=day_offset)

            for hour in self.preferred_hours:
                candidate = candidate_day.replace(hour=hour)

                if candidate >= earliest:
                    return candidate

        return earliest + timedelta(minutes=self.min_gap_minutes)