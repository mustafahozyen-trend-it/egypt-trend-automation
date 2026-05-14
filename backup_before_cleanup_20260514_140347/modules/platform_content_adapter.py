from __future__ import annotations

from typing import Any

from src.modules.logger import get_logger
from src.modules.platform_profiles import PlatformProfiles

logger = get_logger("platform_content_adapter")


class PlatformContentAdapter:
    def __init__(self) -> None:
        self.profiles = PlatformProfiles()

    def adapt(
        self,
        *,
        platform: str,
        content: dict[str, Any],
        strategy: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        strategy = strategy or {}
        profile = self.profiles.get(platform)

        hook = str(content.get("hook", "") or strategy.get("best_hook_text", ""))
        caption_ar = str(content.get("caption_ar", ""))
        caption_en = str(content.get("caption_en", ""))
        hashtags_ar = self._ensure_list(content.get("hashtags_ar", []))
        hashtags_en = self._ensure_list(content.get("hashtags_en", []))

        title = self._build_title(platform, hook, content, strategy)
        caption = self._build_caption(platform, hook, caption_ar, caption_en, profile)
        hashtags = self._build_hashtags(platform, hashtags_ar, hashtags_en, profile)
        cta = self._build_cta(platform, profile)

        adapted = {
            "platform": platform,
            "title": title,
            "caption": caption,
            "hashtags": hashtags,
            "cta": cta,
            "hook": hook,
            "duration_preference": profile.get("preferred_duration_seconds", []),
            "profile_rules": {
                "caption_style": profile.get("caption_style", ""),
                "title_style": profile.get("title_style", ""),
                "max_hashtags": profile.get("max_hashtags", 8),
                "avoid": profile.get("avoid", []),
            },
            "metadata": {
                "adapted_for": platform,
                "content_type": profile.get("content_type"),
                "tone": profile.get("tone"),
            },
        }

        logger.info(f"Platform content adapted for {platform}")
        return adapted

    def generate_variants(
        self,
        *,
        content: dict[str, Any],
        strategy: dict[str, Any] | None = None,
        platforms: list[str] | None = None,
    ) -> dict[str, dict[str, Any]]:
        platforms = platforms or ["tiktok", "instagram_reels", "youtube_shorts", "telegram"]

        return {
            platform: self.adapt(
                platform=platform,
                content=content,
                strategy=strategy,
            )
            for platform in platforms
        }

    def _build_title(
        self,
        platform: str,
        hook: str,
        content: dict[str, Any],
        strategy: dict[str, Any],
    ) -> str:
        trend_title = str(content.get("trend_title", "") or strategy.get("approved_reach_idea", {}).get("idea_title", ""))

        if platform == "youtube_shorts":
            return self._trim(hook or trend_title, 80)

        if platform == "tiktok":
            return self._trim(hook or trend_title, 60)

        if platform == "instagram_reels":
            return self._trim(hook or trend_title, 60)

        return self._trim(trend_title or hook, 80)

    def _build_caption(
        self,
        platform: str,
        hook: str,
        caption_ar: str,
        caption_en: str,
        profile: dict[str, Any],
    ) -> str:
        base = caption_ar or caption_en or hook

        if platform == "tiktok":
            return self._trim(f"{hook}\n\n{base}", 500)

        if platform == "instagram_reels":
            return self._trim(f"{base}\n\n{self._soft_question()}", 700)

        if platform == "youtube_shorts":
            return self._trim(f"{hook}\n\n{base}", 900)

        if platform == "telegram":
            return self._trim(f"Preview:\n{hook}\n\n{base}", 1000)

        return self._trim(base, 700)

    def _build_hashtags(
        self,
        platform: str,
        hashtags_ar: list[str],
        hashtags_en: list[str],
        profile: dict[str, Any],
    ) -> list[str]:
        max_hashtags = int(profile.get("max_hashtags", 8) or 8)

        if platform == "youtube_shorts":
            merged = ["#Shorts"] + hashtags_en + hashtags_ar
        elif platform == "instagram_reels":
            merged = hashtags_ar + hashtags_en
        elif platform == "tiktok":
            merged = hashtags_ar + hashtags_en
        else:
            merged = hashtags_ar[:4] + hashtags_en[:4]

        cleaned = []
        seen = set()

        for tag in merged:
            tag = str(tag).strip()
            if not tag:
                continue
            if not tag.startswith("#"):
                tag = "#" + tag
            key = tag.lower()
            if key in seen:
                continue
            seen.add(key)
            cleaned.append(tag)

        return cleaned[:max_hashtags]

    def _build_cta(self, platform: str, profile: dict[str, Any]) -> str:
        if platform == "tiktok":
            return "كنت متوقع النهاية؟"
        if platform == "instagram_reels":
            return "ابعت ده لحد هيضحك عليه"
        if platform == "youtube_shorts":
            return "تابع للمزيد من اللقطات الغريبة"
        if platform == "telegram":
            return "راجع واعتمد أو ارفض"
        return "قول رأيك"

    def _soft_question(self) -> str:
        return "كنت متوقع ده؟"

    def _ensure_list(self, value: Any) -> list[str]:
        if isinstance(value, list):
            return [str(x) for x in value]
        if isinstance(value, str):
            return [x.strip() for x in value.split() if x.strip()]
        return []

    def _trim(self, text: str, max_len: int) -> str:
        text = str(text).strip()
        if len(text) <= max_len:
            return text
        return text[: max_len - 3].rstrip() + "..."