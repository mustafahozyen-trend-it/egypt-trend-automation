from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from src.modules.logger import get_logger

logger = get_logger("creative_calendar")


class CreativeCalendar:
    """Plans a safe, non-spam publishing calendar."""

    def __init__(self, max_posts_per_day: int = 2, preferred_hours: list[int] | None = None) -> None:
        self.max_posts_per_day = max_posts_per_day
        self.preferred_hours = preferred_hours or [12, 18, 21]

    def build_week_plan(
        self,
        *,
        start_date: datetime | None = None,
        platforms: list[str] | None = None,
        content_pillars: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        start_date = start_date or datetime.utcnow()
        platforms = platforms or ["tiktok", "instagram_reels", "youtube_shorts"]
        content_pillars = content_pillars or []

        days = []
        pillar_index = 0

        for day_offset in range(7):
            day = start_date + timedelta(days=day_offset)
            slots = []

            for post_index in range(self.max_posts_per_day):
                hour = self.preferred_hours[post_index % len(self.preferred_hours)]
                platform = platforms[(day_offset + post_index) % len(platforms)]

                pillar = {}
                if content_pillars:
                    pillar = content_pillars[pillar_index % len(content_pillars)]
                    pillar_index += 1

                slots.append({
                    "time": day.replace(hour=hour, minute=0, second=0, microsecond=0).isoformat(),
                    "platform": platform,
                    "pillar": pillar.get("pillar", "general_high_reach"),
                    "status": "planned",
                    "human_approval_required": True,
                })

            days.append({"date": day.date().isoformat(), "slots": slots})

        plan = {
            "calendar_type": "weekly",
            "max_posts_per_day": self.max_posts_per_day,
            "days": days,
            "rules": {
                "no_bulk_publish": True,
                "human_approval_required": True,
                "avoid_duplicate_assets": True,
                "min_gap_between_posts": "90_minutes_or_more",
            },
        }

        logger.info("Creative calendar weekly plan generated")
        return plan