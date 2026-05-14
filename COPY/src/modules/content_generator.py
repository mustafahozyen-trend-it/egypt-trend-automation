"""Content generator module.

Converts a selected trend into a full content package including
hooks, captions, hashtags, image prompts, and video prompts.
Uses Gemini API for AI-powered content generation.
"""

from __future__ import annotations

import json
import os
from typing import Any, Optional

import aiohttp

from src.modules.config_manager import get_config
from src.modules.logger import get_logger
from src.utils.models import ContentPackage, ScoredTrend
from src.utils.retry import retry_async

logger = get_logger("content_generator")


class ContentGenerator:
    """Generates complete content packages from selected trends.

    Uses Gemini API to generate contextually relevant, culturally
    appropriate content for the Egyptian audience.

    Output includes:
    - Content angle and hook
    - Image concept + generation prompt
    - Video concept + generation prompt (scene-by-scene)
    - Arabic and English captions
    - Hashtag sets for both languages
    - Platform-specific variants
    """

    GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(self) -> None:
        self.config = get_config()
        self.api_key = os.environ.get("GEMINI_API_KEY", "") or self.config.get("gemini.api_key", "")
        self.model = self.config.get("gemini.model", "gemini-2.0-flash-exp")
        self.image_style = self.config.get(
            "content.image_style",
            "vibrant, modern, social-media-optimized",
        )
        self.video_style = self.config.get(
            "content.video_style",
            "fast-paced, hook-first, vertical",
        )
        self.include_cta = self.config.get("content.include_cta", True)
        self.cta_ar = self.config.get("content.cta_text_ar", "تابعونا للمزيد!")
        self.cta_en = self.config.get("content.cta_text_en", "Follow us for more!")

    @retry_async(max_attempts=3, base_delay=5.0)
    async def generate(self, scored_trend: ScoredTrend) -> ContentPackage:
        """Generate a complete content package for a selected trend.

        Args:
            scored_trend: The selected scored trend.

        Returns:
            ContentPackage with all generated content.
        """
        trend = scored_trend.trend
        logger.info(f"Generating content package for: '{trend.title}'")

        # Build the comprehensive prompt
        prompt = self._build_generation_prompt(scored_trend)

        # Call Gemini API
        response = await self._call_gemini(prompt)

        # Parse the response into a ContentPackage
        package = self._parse_response(response, scored_trend)

        logger.info(
            f"Content package generated: "
            f"hook={len(package.hook)}chars, "
            f"caption_ar={len(package.caption_ar)}chars, "
            f"caption_en={len(package.caption_en)}chars, "
            f"hashtags_ar={len(package.hashtags_ar)}, "
            f"hashtags_en={len(package.hashtags_en)}"
        )

        return package

    def _build_generation_prompt(self, scored_trend: ScoredTrend) -> str:
        """Build the content generation prompt for Gemini."""
        trend = scored_trend.trend
        score = scored_trend.score

        return f"""You are an expert social media content creator specializing in Egyptian culture and trends. Generate a complete content package for the following trending topic in Egypt.

TREND INFORMATION:
- Title: {trend.title}
- Description: {trend.description}
- Why Trending: {trend.why_trending}
- Keywords: {', '.join(trend.keywords)}
- Sources: {', '.join(s.value for s in trend.sources)}
- Virality Score: {score.virality_score:.2f}
- Egypt Relevance: {score.egypt_relevance_score:.2f}
- Visual Potential: {score.visual_potential_score:.2f}
- Memeability: {score.memeability_score:.2f}

TARGET AUDIENCE:
- Egyptian youth and young adults (18-35)
- Arabic-speaking, social media savvy
- Interested in entertainment, humor, culture, tech

GENERATE THE FOLLOWING (respond in valid JSON):

{{
    "content_angle": "Brief creative angle for this content (1-2 sentences)",
    "hook": "Attention-grabbing opening line/hook (Arabic, compelling, under 10 words)",
    "concept_summary": "Short concept summary (2-3 sentences)",

    "image_concept": "Detailed description of the image to create (what it shows, mood, colors)",
    "image_prompt": "Detailed image generation prompt optimized for AI image generation. Style: {self.image_style}. Be specific about composition, colors, lighting, style. Do NOT include real people or faces. Max 200 words.",
    "image_style_notes": "Additional style notes for the image",

    "video_concept": "Overall video concept description",
    "video_scenes": [
        "Scene 1: Opening hook (2-3 seconds) - description",
        "Scene 2: Main content (5-7 seconds) - description",
        "Scene 3: Climax/twist (3-4 seconds) - description",
        "Scene 4: CTA/ending (2-3 seconds) - description"
    ],
    "video_prompt": "Detailed video generation prompt. 9:16 vertical format, {self.video_style}. Hook-first approach. Describe motion, transitions, visual flow. Max 300 words.",
    "video_pacing": "Description of pacing and rhythm",
    "video_hook": "The opening visual hook for the first 2 seconds",

    "caption_ar": "Arabic caption for social media (include emojis, keep it casual and engaging, 150-300 chars)",
    "caption_en": "English caption for social media (include emojis, casual and engaging, 150-300 chars)",

    "hashtags_ar": ["hashtag1_ar", "hashtag2_ar", "hashtag3_ar", "hashtag4_ar", "hashtag5_ar", "hashtag6_ar", "hashtag7_ar", "hashtag8_ar"],
    "hashtags_en": ["hashtag1_en", "hashtag2_en", "hashtag3_en", "hashtag4_en", "hashtag5_en", "hashtag6_en", "hashtag7_en", "hashtag8_en"],

    "platform_variants": {{
        "instagram": {{
            "caption": "Instagram-optimized caption (Arabic)",
            "hashtags": "Instagram hashtag string"
        }},
        "tiktok": {{
            "caption": "TikTok-optimized caption (Arabic, shorter)",
            "hashtags": "TikTok hashtag string"
        }},
        "facebook": {{
            "caption": "Facebook-optimized caption (Arabic, more detailed)",
            "hashtags": "Facebook hashtag string"
        }}
    }}
}}

IMPORTANT RULES:
1. All Arabic text should be in Egyptian dialect (عامية مصرية) where appropriate
2. Image prompts must NOT include real people, celebrities, or political figures
3. Keep content positive, entertaining, and culturally appropriate for Egypt
4. Hashtags should include relevant trending tags and Egyptian-specific tags
5. Video concept should be optimized for 9:16 vertical short-form (Reels/TikTok/Shorts)
6. The hook must grab attention in the first 2 seconds
7. Respond ONLY with valid JSON, no markdown formatting"""

    async def _call_gemini(self, prompt: str) -> dict[str, Any]:
        """Call Gemini API with the generation prompt.

        Args:
            prompt: The prompt to send.

        Returns:
            Parsed response dictionary.
        """
        if not self.api_key:
            logger.warning("Gemini API key not configured. Using fallback content.")
            return {}

        url = f"{self.GEMINI_API_URL}/{self.model}:generateContent"
        params = {"key": self.api_key}
        payload = {
            "contents": [
                {
                    "parts": [{"text": prompt}]
                }
            ],
            "generationConfig": {
                "temperature": 0.8,
                "topP": 0.9,
                "maxOutputTokens": 4096,
                "responseMimeType": "application/json",
            },
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(url, params=params, json=payload) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    # Extract text from Gemini response
                    candidates = data.get("candidates", [])
                    if candidates:
                        text = (
                            candidates[0]
                            .get("content", {})
                            .get("parts", [{}])[0]
                            .get("text", "{}")
                        )
                        try:
                            # Clean potential markdown code blocks
                            text = text.strip()
                            if text.startswith("```"):
                                text = text.split("\n", 1)[-1]
                            if text.endswith("```"):
                                text = text.rsplit("```", 1)[0]
                            text = text.strip()
                            return json.loads(text)
                        except json.JSONDecodeError as e:
                            logger.error(f"Failed to parse Gemini response: {e}")
                            logger.debug(f"Raw response: {text[:500]}")
                            return {}
                else:
                    error_text = await resp.text()
                    logger.error(
                        f"Gemini API error {resp.status}: {error_text[:300]}"
                    )
                    raise Exception(
                        f"Gemini API returned status {resp.status}"
                    )

    def _parse_response(
        self, response: dict[str, Any], scored_trend: ScoredTrend
    ) -> ContentPackage:
        """Parse Gemini response into a ContentPackage.

        Falls back to basic content if response is empty or incomplete.
        """
        trend = scored_trend.trend

        if not response:
            return self._generate_fallback(scored_trend)

        return ContentPackage(
            trend_id=trend.id,
            trend_title=trend.title,
            content_angle=response.get("content_angle", f"Trending in Egypt: {trend.title}"),
            hook=response.get("hook", trend.title),
            concept_summary=response.get("concept_summary", trend.description),
            image_concept=response.get("image_concept", ""),
            image_prompt=response.get(
                "image_prompt",
                self._build_fallback_image_prompt(trend.title),
            ),
            image_style_notes=response.get("image_style_notes", self.image_style),
            video_concept=response.get("video_concept", ""),
            video_prompt=response.get(
                "video_prompt",
                self._build_fallback_video_prompt(trend.title),
            ),
            video_scenes=response.get("video_scenes", []),
            video_pacing=response.get("video_pacing", "Fast-paced, hook-first"),
            video_hook=response.get("video_hook", ""),
            caption_ar=response.get("caption_ar", f"🔥 {trend.title} - ترند اليوم في مصر!"),
            caption_en=response.get("caption_en", f"🔥 {trend.title} - Trending in Egypt today!"),
            hashtags_ar=response.get("hashtags_ar", [
                f"#{trend.title.replace(' ', '_')}",
                "#مصر", "#ترند", "#ترند_مصر",
                "#تريند", "#اكسبلور", "#فيرال", "#ترندات",
            ]),
            hashtags_en=response.get("hashtags_en", [
                f"#{trend.title.replace(' ', '')}",
                "#Egypt", "#Trending", "#EgyptTrend",
                "#Viral", "#ForYou", "#Explore", "#TrendingNow",
            ]),
            platform_variants=response.get("platform_variants", {}),
            cta_ar=self.cta_ar if self.include_cta else "",
            cta_en=self.cta_en if self.include_cta else "",
        )

    def _generate_fallback(self, scored_trend: ScoredTrend) -> ContentPackage:
        """Generate basic fallback content when API is unavailable."""
        trend = scored_trend.trend
        logger.warning("Using fallback content generation (no API response)")

        return ContentPackage(
            trend_id=trend.id,
            trend_title=trend.title,
            content_angle=f"Today's hottest trend in Egypt: {trend.title}",
            hook=f"🔥 {trend.title}",
            concept_summary=trend.description or f"{trend.title} is trending across Egypt",
            image_concept=f"A vibrant, eye-catching visual representing {trend.title}",
            image_prompt=self._build_fallback_image_prompt(trend.title),
            image_style_notes=self.image_style,
            video_concept=f"A dynamic short-form video about {trend.title}",
            video_prompt=self._build_fallback_video_prompt(trend.title),
            video_scenes=[
                f"Scene 1: Bold text '{trend.title}' with animated entrance (2s)",
                "Scene 2: Visual representation of the trend with motion graphics (5s)",
                "Scene 3: Key moment / visual climax (4s)",
                f"Scene 4: CTA overlay with hashtags (3s)",
            ],
            video_pacing="Fast-paced, hook-first, 15 seconds total",
            video_hook=f"Visual explosion revealing '{trend.title}'",
            caption_ar=f"🔥 {trend.title}\n\nاللي الكل بيتكلم عنه النهاردة! 🇪🇬\n\n{self.cta_ar}",
            caption_en=f"🔥 {trend.title}\n\nWhat everyone in Egypt is talking about today! 🇪🇬\n\n{self.cta_en}",
            hashtags_ar=[
                f"#{trend.title.replace(' ', '_')}",
                "#مصر", "#ترند", "#ترند_مصر",
                "#تريند", "#اكسبلور", "#فيرال", "#ترندات",
            ],
            hashtags_en=[
                f"#{trend.title.replace(' ', '')}",
                "#Egypt", "#Trending", "#EgyptTrend",
                "#Viral", "#ForYou", "#Explore", "#TrendingNow",
            ],
            platform_variants={},
            cta_ar=self.cta_ar,
            cta_en=self.cta_en,
        )

    def _build_fallback_image_prompt(self, title: str) -> str:
        """Build a safe fallback image generation prompt."""
        return (
            f"A vibrant, modern social media graphic about '{title}'. "
            f"Abstract geometric design with bold Egyptian-inspired colors "
            f"(gold, turquoise, deep blue). Neon accents, dynamic composition. "
            f"Clean typography space for text overlay. No people or faces. "
            f"Style: {self.image_style}. 1080x1080 square format."
        )

    def _build_fallback_video_prompt(self, title: str) -> str:
        """Build a safe fallback video generation prompt."""
        return (
            f"A dynamic 15-second vertical video (9:16) about '{title}'. "
            f"Opening: Bold animated text reveal with particle effects. "
            f"Middle: Smooth camera motion through abstract 3D scene with "
            f"Egyptian-inspired geometric patterns, golden and turquoise hues. "
            f"Climax: Zoom burst effect with glowing neon elements. "
            f"Ending: Clean fade with logo space. "
            f"Style: {self.video_style}. Cinematic lighting, fast transitions, "
            f"energetic feel. No real people. Hook-first format."
        )
