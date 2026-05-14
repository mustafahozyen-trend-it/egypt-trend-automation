from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from src.modules.logger import get_logger

logger = get_logger("spam_guard")


class SpamGuard:
    def __init__(
        self,
        max_posts_per_day_per_platform: int = 2,
        min_minutes_between_posts: int = 90,
        max_hashtags: int = 8,
    ) -> None:
        self.max_posts_per_day_per_platform = max_posts_per_day_per_platform
        self.min_minutes_between_posts = min_minutes_between_posts
        self.max_hashtags = max_hashtags

    def check(
        self,
        *,
        candidate: dict[str, Any],
        history: list[dict[str, Any]],
    ) -> dict[str, Any]:
        issues: list[str] = []
        warnings: list[str] = []

        platform = str(candidate.get("platform", "")).lower()
        caption_hash = candidate.get("caption_hash")
        content_hash = candidate.get("content_hash")
        asset_hash = candidate.get("asset_hash")
        hashtags = candidate.get("hashtags", []) or []

        if self._is_duplicate_content(content_hash, history):
            issues.append("duplicate_content")

        if self._is_duplicate_caption(caption_hash, history):
            issues.append("duplicate_caption")

        if self._is_duplicate_asset(asset_hash, history):
            issues.append("duplicate_asset")

        if len(hashtags) > self.max_hashtags:
            issues.append("hashtag_stuffing")

        if self._has_repetitive_hashtags(hashtags):
            warnings.append("repetitive_hashtags")

        frequency_result = self._check_frequency(platform, history)
        if not frequency_result["passed"]:
            issues.append(frequency_result["reason"])

        if self._has_engagement_bait(str(candidate.get("caption", ""))):
            issues.append("engagement_bait")

        if self._looks_misleading(candidate):
            issues.append("misleading_metadata")

        spam_risk = "low"
        if len(issues) >= 2:
            spam_risk = "high"
        elif len(issues) == 1 or warnings:
            spam_risk = "medium"

        decision = "allow"
        if spam_risk == "high":
            decision = "block"
        elif spam_risk == "medium":
            decision = "hold_for_review"

        result = {
            "decision": decision,
            "spam_risk": spam_risk,
            "issues": issues,
            "warnings": warnings,
            "checked_at": datetime.utcnow().isoformat(),
        }

        logger.info(f"SpamGuard: decision={decision} risk={spam_risk}")
        return result

    def _is_duplicate_content(
        self,
        content_hash: str | None,
        history: list[dict[str, Any]],
    ) -> bool:
        if not content_hash:
            return False

        return any(item.get("content_hash") == content_hash for item in history)

    def _is_duplicate_caption(
        self,
        caption_hash: str | None,
        history: list[dict[str, Any]],
    ) -> bool:
        if not caption_hash:
            return False

        return any(item.get("caption_hash") == caption_hash for item in history)

    def _is_duplicate_asset(
        self,
        asset_hash: str | None,
        history: list[dict[str, Any]],
    ) -> bool:
        if not asset_hash:
            return False

        return any(item.get("asset_hash") == asset_hash for item in history)

    def _has_repetitive_hashtags(self, hashtags: list[str]) -> bool:
        cleaned = [str(tag).lower().strip() for tag in hashtags]
        return len(cleaned) != len(set(cleaned))

    def _check_frequency(
        self,
        platform: str,
        history: list[dict[str, Any]],
    ) -> dict[str, Any]:
        now = datetime.utcnow()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

        platform_posts_today = []
        latest_post_time: datetime | None = None

        for item in history:
            if str(item.get("platform", "")).lower() != platform:
                continue

            published_at = item.get("published_at") or item.get("created_at")
            if not published_at:
                continue

            try:
                dt = datetime.fromisoformat(str(published_at))
            except Exception:
                continue

            if dt >= today_start:
                platform_posts_today.append(item)

            if latest_post_time is None or dt > latest_post_time:
                latest_post_time = dt

        if len(platform_posts_today) >= self.max_posts_per_day_per_platform:
            return {
                "passed": False,
                "reason": "daily_platform_limit_exceeded",
            }

        if latest_post_time:
            min_gap = timedelta(minutes=self.min_minutes_between_posts)
            if now - latest_post_time < min_gap:
                return {
                    "passed": False,
                    "reason": "posting_too_frequently",
                }

        return {"passed": True, "reason": ""}

    def _has_engagement_bait(self, caption: str) -> bool:
        text = caption.lower()

        bait_phrases = [
            "like for like",
            "follow for follow",
            "share this or",
            "لايك غصب",
            "اعمل لايك عشان",
            "تابعني اتابعك",
            "شير اجباري",
        ]

        return any(phrase in text for phrase in bait_phrases)

    def _looks_misleading(self, candidate: dict[str, Any]) -> bool:
        caption = str(candidate.get("caption", "")).lower()
        title = str(candidate.get("title", "")).lower()

        misleading_words = [
            "official",
            "breaking",
            "confirmed",
            "حصري رسمي",
            "خبر عاجل",
            "مؤكد",
        ]

        return any(word in caption or word in title for word in misleading_words)