from __future__ import annotations

from datetime import datetime
from typing import Any

from src.modules.logger import get_logger

logger = get_logger("platform_insights_collector")


class PlatformInsightsCollector:
    """Collects/manual-normalizes platform metrics.

    V1 is manual-first:
    You enter metrics from TikTok/Reels/Shorts manually or later via API.
    """

    def normalize_metrics(
        self,
        *,
        platform: str,
        raw_metrics: dict[str, Any],
    ) -> dict[str, Any]:
        views = self._num(raw_metrics.get("views"))
        likes = self._num(raw_metrics.get("likes"))
        comments = self._num(raw_metrics.get("comments"))
        shares = self._num(raw_metrics.get("shares"))
        saves = self._num(raw_metrics.get("saves"))
        followers_gained = self._num(raw_metrics.get("followers_gained"))

        avg_watch_seconds = self._num(raw_metrics.get("avg_watch_seconds"))
        duration_seconds = self._num(raw_metrics.get("duration_seconds"))
        completion_rate = self._num(raw_metrics.get("completion_rate"))

        if not completion_rate and duration_seconds > 0:
            completion_rate = min(avg_watch_seconds / duration_seconds, 1.0)

        engagement_rate = 0.0
        if views > 0:
            engagement_rate = (likes + comments + shares + saves) / views

        share_rate = shares / views if views > 0 else 0.0
        comment_rate = comments / views if views > 0 else 0.0
        save_rate = saves / views if views > 0 else 0.0
        follow_rate = followers_gained / views if views > 0 else 0.0

        normalized = {
            "platform": platform,
            "views": views,
            "likes": likes,
            "comments": comments,
            "shares": shares,
            "saves": saves,
            "followers_gained": followers_gained,
            "avg_watch_seconds": avg_watch_seconds,
            "duration_seconds": duration_seconds,
            "completion_rate": round(completion_rate, 4),
            "engagement_rate": round(engagement_rate, 4),
            "share_rate": round(share_rate, 4),
            "comment_rate": round(comment_rate, 4),
            "save_rate": round(save_rate, 4),
            "follow_rate": round(follow_rate, 4),
            "collected_at": datetime.utcnow().isoformat(),
        }

        logger.info(f"Insights normalized for {platform}")
        return normalized

    def _num(self, value: Any) -> float:
        if isinstance(value, (int, float)):
            return float(value)

        if isinstance(value, str):
            value = value.replace(",", "").strip()
            try:
                return float(value)
            except Exception:
                return 0.0

        return 0.0