from __future__ import annotations

from typing import Any

from src.modules.logger import get_logger
from src.modules.platform_profiles import PlatformProfiles

logger = get_logger("platform_rules_engine")


class PlatformRulesEngine:
    def __init__(self) -> None:
        self.profiles = PlatformProfiles()

    def evaluate(
        self,
        *,
        platform: str,
        adapted_content: dict[str, Any],
    ) -> dict[str, Any]:
        profile = self.profiles.get(platform)

        issues: list[str] = []
        warnings: list[str] = []

        title = str(adapted_content.get("title", ""))
        caption = str(adapted_content.get("caption", ""))
        hashtags = adapted_content.get("hashtags", []) or []

        max_hashtags = int(profile.get("max_hashtags", 8) or 8)

        if len(hashtags) > max_hashtags:
            issues.append("too_many_hashtags")

        if not caption.strip():
            issues.append("empty_caption")

        if platform == "youtube_shorts":
            if not title.strip():
                issues.append("youtube_title_required")
            if self._looks_misleading(title, caption):
                issues.append("misleading_metadata")

        if platform == "instagram_reels":
            if self._has_watermark_risk(caption):
                warnings.append("possible_watermark_or_repost_language")
            if self._has_hashtag_stuffing(hashtags):
                issues.append("hashtag_stuffing")

        if platform == "tiktok":
            if self._has_engagement_bait(caption):
                issues.append("engagement_bait")
            if self._has_hashtag_stuffing(hashtags):
                warnings.append("possible_hashtag_stuffing")

        if self._has_repetition(caption):
            warnings.append("repetitive_caption_pattern")

        decision = "allow"
        if issues:
            decision = "reject"
        elif warnings:
            decision = "hold_for_review"

        result = {
            "platform": platform,
            "decision": decision,
            "issues": issues,
            "warnings": warnings,
            "profile_used": profile,
        }

        logger.info(f"PlatformRulesEngine: {platform} decision={decision}")
        return result

    def evaluate_all(
        self,
        variants: dict[str, dict[str, Any]],
    ) -> dict[str, dict[str, Any]]:
        return {
            platform: self.evaluate(platform=platform, adapted_content=content)
            for platform, content in variants.items()
        }

    def _has_engagement_bait(self, text: str) -> bool:
        text = text.lower()

        bait = [
            "like for like",
            "follow for follow",
            "تابعني اتابعك",
            "اعمل لايك عشان",
            "لايك غصب",
            "شير اجباري",
        ]

        return any(item in text for item in bait)

    def _looks_misleading(self, title: str, caption: str) -> bool:
        text = f"{title} {caption}".lower()

        risky = [
            "official",
            "confirmed",
            "breaking",
            "حصري رسمي",
            "خبر عاجل",
            "مؤكد 100",
        ]

        return any(item in text for item in risky)

    def _has_watermark_risk(self, caption: str) -> bool:
        text = caption.lower()

        risky = [
            "repost",
            "منقول",
            "credits",
            "credit:",
            "tiktok watermark",
        ]

        return any(item in text for item in risky)

    def _has_hashtag_stuffing(self, hashtags: list[Any]) -> bool:
        if len(hashtags) > 10:
            return True

        cleaned = [str(tag).lower().strip() for tag in hashtags]
        return len(cleaned) != len(set(cleaned))

    def _has_repetition(self, caption: str) -> bool:
        words = [w for w in caption.lower().split() if len(w) > 2]
        if len(words) < 8:
            return False

        unique_ratio = len(set(words)) / max(len(words), 1)
        return unique_ratio < 0.45