from __future__ import annotations

import json
import os
from typing import Any

import aiohttp

from src.modules.config_manager import get_config
from src.modules.logger import get_logger
from src.utils.models import ContentPackage, ScoredTrend
from src.utils.retry import retry_async

logger = get_logger("content_generator")


class ContentGenerator:
    OPENAI_API_URL = "https://api.openai.com/v1/chat/completions"

    def __init__(self) -> None:
        self.config = get_config()
        self.openai_key = (
            os.getenv("OPENAI_API_KEY", "")
            or self.config.get("openai.api_key", "")
        ).strip()
        self.openai_models = ["gpt-4o-mini"]

    @retry_async(max_attempts=3, base_delay=3.0)
    async def generate(
        self,
        scored_trend: ScoredTrend,
        strategy: dict[str, Any] | None = None,
    ) -> ContentPackage:
        trend = scored_trend.trend
        logger.info(f"Generating content package for: '{trend.title}'")

        prompt = self._build_prompt(scored_trend, strategy)

        for model in self.openai_models:
            try:
                logger.info(f"Trying OpenAI: {model}")
                response = await self._call_openai(prompt, model)
                if response:
                    logger.info(f"OpenAI succeeded: {model}")
                    return self._parse_response(response, scored_trend)
            except Exception as e:
                logger.warning(f"OpenAI failed [{model}]: {e}")

        logger.warning("OpenAI failed -> using fallback")
        return self._generate_fallback(scored_trend)

    def _build_prompt(
        self,
        scored_trend: ScoredTrend,
        strategy: dict[str, Any] | None = None,
    ) -> str:
        trend = scored_trend.trend

        best_hook = ""
        scene_blueprint = {}
        optimized_image_prompt = ""

        if strategy:
            best_hook = str(strategy.get("best_hook_text", ""))
            scene_blueprint = strategy.get("scene_blueprint", {}) or {}
            optimized_image_prompt = str(strategy.get("optimized_image_prompt", ""))

        strategy_block = ""
        if strategy:
            strategy_block = f"""
CONTENT INTELLIGENCE PACKAGE:
{json.dumps(strategy, ensure_ascii=False, indent=2, default=str)}
"""

        return f"""You are a Viral Short-Form Content Director for TikTok, Instagram Reels, and YouTube Shorts targeting Egyptian and Arabic audiences.

{strategy_block}

MANDATORY BEST HOOK:
{best_hook}

SCENE BLUEPRINT:
{json.dumps(scene_blueprint, ensure_ascii=False, indent=2, default=str)}

OPTIMIZED IMAGE PROMPT TO USE OR IMPROVE:
{optimized_image_prompt}

MISSION:
Create highly viral, safe, family-friendly short-form content.

TREND:
{trend.title}

DESCRIPTION:
{trend.description}

RULES:
- Use Egyptian slang.
- Hook must use or improve the mandatory best hook.
- Image prompt must follow the optimized image prompt.
- Visual-first idea.
- First 1-2 seconds must stop scrolling.
- No politics.
- No religious controversy.
- No real celebrities.
- No brands/logos.
- No dangerous actions.
- No medical or financial claims.
- No direct targeting of children.

OUTPUT STRICT VALID JSON ONLY:

{{
  "content_angle": "",
  "hook": "",
  "concept_summary": "",
  "image_prompt": "",
  "video_prompt": "",
  "caption_ar": "",
  "caption_en": "",
  "hashtags_ar": [],
  "hashtags_en": []
}}
"""

    async def _call_openai(self, prompt: str, model: str) -> dict[str, Any]:
        if not self.openai_key:
            logger.warning("OpenAI key missing.")
            return {}

        headers = {
            "Authorization": f"Bearer {self.openai_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": "Return valid JSON only. No markdown."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.85,
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.OPENAI_API_URL,
                headers=headers,
                json=payload,
            ) as resp:
                if resp.status != 200:
                    error_text = await resp.text()
                    logger.warning(f"OpenAI error: {error_text[:500]}")
                    return {}

                data = await resp.json()
                text = data["choices"][0]["message"]["content"]
                return self._safe_json(text)

    def _safe_json(self, text: str) -> dict[str, Any]:
        try:
            cleaned = text.strip()

            if cleaned.startswith("```json"):
                cleaned = cleaned.replace("```json", "", 1).strip()

            if cleaned.startswith("```"):
                cleaned = cleaned.replace("```", "", 1).strip()

            if cleaned.endswith("```"):
                cleaned = cleaned[:-3].strip()

            return json.loads(cleaned)
        except Exception as e:
            logger.warning(f"Failed to parse OpenAI JSON: {e}")
            return {}

    def _parse_response(
        self,
        response: dict[str, Any],
        scored_trend: ScoredTrend,
    ) -> ContentPackage:
        trend = scored_trend.trend

        return ContentPackage(
            trend_id=trend.id,
            trend_title=trend.title,
            content_angle=str(response.get("content_angle", "")),
            hook=str(response.get("hook", trend.title)),
            concept_summary=str(response.get("concept_summary", "")),
            image_concept="",
            image_prompt=str(response.get("image_prompt", "")),
            image_style_notes="",
            video_concept="",
            video_prompt=str(response.get("video_prompt", "")),
            video_scenes=[],
            video_pacing="fast short-form",
            video_hook=str(response.get("hook", "")),
            caption_ar=str(response.get("caption_ar", "")),
            caption_en=str(response.get("caption_en", "")),
            hashtags_ar=self._ensure_list(response.get("hashtags_ar", [])),
            hashtags_en=self._ensure_list(response.get("hashtags_en", [])),
            platform_variants={},
            cta_ar="تابعنا",
            cta_en="Follow",
        )

    def _ensure_list(self, value: Any) -> list[str]:
        if isinstance(value, list):
            return [str(item) for item in value]

        if isinstance(value, str):
            return [item.strip() for item in value.split() if item.strip()]

        return []

    def _generate_fallback(self, scored_trend: ScoredTrend) -> ContentPackage:
        trend = scored_trend.trend

        return ContentPackage(
            trend_id=trend.id,
            trend_title=trend.title,
            content_angle="Fallback safe viral angle",
            hook=f"🔥 {trend.title}",
            concept_summary=str(trend.description),
            image_concept="مشهد بصري آمن ومبهج مستوحى من الترند",
            image_prompt=(
                "A safe cinematic vertical 9:16 social media image, "
                "playful cartoon-style visual inspired by the trend, "
                "no real people, no logos, no copyrighted characters, "
                "strong lighting, clear subject, high detail"
            ),
            image_style_notes="safe, cinematic, vertical, social-media-ready",
            video_concept="فيديو قصير آمن ومناسب للسوشيال ميديا",
            video_prompt=(
                "Short vertical cinematic video, strong first-frame hook, "
                "safe playful visual story, fast pacing, loop ending, no real people"
            ),
            video_scenes=[],
            video_pacing="fast short-form",
            video_hook=f"🔥 {trend.title}",
            caption_ar=f"🔥 {trend.title}\n\nإيه رأيك؟",
            caption_en=f"🔥 {trend.title}",
            hashtags_ar=["#ترند", "#مصر", "#كوميدي", "#فيديوهات_قصيرة"],
            hashtags_en=["#Trending", "#Egypt", "#Shorts", "#Viral"],
            platform_variants={},
            cta_ar="تابعنا",
            cta_en="Follow",
        )