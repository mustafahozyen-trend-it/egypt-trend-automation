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
    async def generate(self, scored_trend: ScoredTrend) -> ContentPackage:
        trend = scored_trend.trend
        logger.info(f"Generating content package for: '{trend.title}'")

        prompt = self._build_prompt(scored_trend)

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

    def _build_prompt(self, scored_trend: ScoredTrend) -> str:
        trend = scored_trend.trend

        return f"""You are a TOP-TIER viral social media creator for Egypt.

You create HIGHLY engaging, viral content like TikTok and Instagram.

STYLE:
- Egyptian slang (عامية مصرية)
- Bold, emotional, funny, or shocking
- Hook must grab attention instantly
- Avoid boring or news-like tone
- Make it feel like a viral post, not an article

TREND:
{trend.title}

DESCRIPTION:
{trend.description}

OUTPUT STRICTLY JSON:

{{
  "content_angle": "creative viral angle",
  "hook": "🔥 very strong hook in Egyptian Arabic (max 8 words)",
  "concept_summary": "short idea",
  "image_prompt": "creative visual WITHOUT real people",
  "video_prompt": "engaging short-form video",
  "caption_ar": "VERY engaging Egyptian Arabic caption with emotion + curiosity + slang",
  "caption_en": "natural English version",
  "hashtags_ar": ["8 strong trending Arabic hashtags"],
  "hashtags_en": ["8 strong trending English hashtags"]
}}

RULES:
- Make it VIRAL, not informational
- Add curiosity or surprise
- Use real Egyptian expressions
- No formal Arabic
- No boring tone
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
                {"role": "system", "content": "Return valid JSON only."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.8,
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.OPENAI_API_URL,
                headers=headers,
                json=payload,
            ) as resp:
                if resp.status != 200:
                    error_text = await resp.text()
                    logger.warning(f"OpenAI error: {error_text}")
                    return {}

                data = await resp.json()
                text = data["choices"][0]["message"]["content"]
                return self._safe_json(text)

    def _safe_json(self, text: str) -> dict[str, Any]:
        try:
            return json.loads(text)
        except:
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
            content_angle=response.get("content_angle", ""),
            hook=response.get("hook", trend.title),
            concept_summary=response.get("concept_summary", ""),
            image_concept="",
            image_prompt=response.get("image_prompt", ""),
            image_style_notes="",
            video_concept="",
            video_prompt=response.get("video_prompt", ""),
            video_scenes=[],
            video_pacing="",
            video_hook="",
            caption_ar=response.get("caption_ar", ""),
            caption_en=response.get("caption_en", ""),
            hashtags_ar=response.get("hashtags_ar", []),
            hashtags_en=response.get("hashtags_en", []),
            platform_variants={},
            cta_ar="تابعنا",
            cta_en="Follow",
        )

    def _generate_fallback(self, scored_trend: ScoredTrend) -> ContentPackage:
        trend = scored_trend.trend

        return ContentPackage(
            trend_id=trend.id,
            trend_title=trend.title,
            content_angle="Fallback",
            hook=f"🔥 {trend.title}",
            concept_summary=trend.description,
            image_concept="",
            image_prompt="",
            image_style_notes="",
            video_concept="",
            video_prompt="",
            video_scenes=[],
            video_pacing="",
            video_hook="",
            caption_ar=f"🔥 {trend.title}",
            caption_en=f"🔥 {trend.title}",
            hashtags_ar=["#ترند"],
            hashtags_en=["#Trending"],
            platform_variants={},
            cta_ar="تابعنا",
            cta_en="Follow",
        )