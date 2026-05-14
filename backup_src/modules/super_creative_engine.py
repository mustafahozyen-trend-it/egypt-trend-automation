"""Super Creative Engine.

Generates a complete production-ready creative package in one AI call:
- compliance-aware creative brief
- image prompt
- video prompt
- captions
- hashtags
- storyboard
- quality checklist
"""

from __future__ import annotations

import json
import os
from typing import Any

import aiohttp

from src.modules.config_manager import get_config
from src.modules.logger import get_logger

logger = get_logger("super_creative_engine")


class SuperCreativeEngine:
    GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(self) -> None:
        self.config = get_config()
        self.api_key = os.environ.get("GEMINI_API_KEY", "") or self.config.get("gemini.api_key", "")
        self.model = self.config.get("gemini.model", "gemini-2.5-flash")

    async def generate_package(
        self,
        trend: Any,
        scored_trend: Any | None = None,
        compliance: dict[str, Any] | None = None,
        audience_mode: str = "family_safe_general",
        cost_mode: str = "cheap",
    ) -> dict[str, Any]:
        prompt = self._build_prompt(
            trend=trend,
            scored_trend=scored_trend,
            compliance=compliance or {},
            audience_mode=audience_mode,
            cost_mode=cost_mode,
        )

        response = await self._call_gemini(prompt)
        if response:
            return response

        return self._fallback_package(trend, compliance or {}, cost_mode)

    def _build_prompt(
        self,
        trend: Any,
        scored_trend: Any | None,
        compliance: dict[str, Any],
        audience_mode: str,
        cost_mode: str,
    ) -> str:
        title = getattr(trend, "title", "")
        description = getattr(trend, "description", "")
        why_trending = getattr(trend, "why_trending", "")
        keywords = getattr(trend, "keywords", [])

        score_text = ""
        if scored_trend is not None:
            score = getattr(scored_trend, "score", None)
            if score is not None:
                score_text = f"""
SCORES:
- Virality: {getattr(score, "virality_score", 0):.2f}
- Egypt relevance: {getattr(score, "egypt_relevance_score", 0):.2f}
- Visual potential: {getattr(score, "visual_potential_score", 0):.2f}
- Memeability: {getattr(score, "memeability_score", 0):.2f}
"""

        return f"""You are a senior creative director, strict Islamic compliance reviewer, Egyptian legal risk reviewer, viral short-form strategist, and AI video prompt engineer.

Your job:
Generate ONE complete production-ready content package for a safe, family-friendly, global trend automation system.

IMPORTANT:
- Return strict JSON only.
- No markdown.
- No explanations outside JSON.
- Apply maximum Islamic compliance.
- Apply strict Egyptian legal compliance.
- Avoid sexualized content, dating, alcohol, drugs, gambling, religious disrespect, LGBTQ promotion, magic/astrology, dangerous challenges, politics, defamation, privacy risks, real people, celebrities, brands, copyrighted characters, unsafe science experiments, medical/financial misinformation.
- If the trend is unsafe, transform it into a safe abstract visual idea.
- Prefer simple, loop-ready, satisfying, curiosity-driven visuals.
- Do not target children directly. Use family-safe/general audience framing.
- Optimize for replay, retention, and low production cost.

TREND:
- Title: {title}
- Description: {description}
- Why trending: {why_trending}
- Keywords: {keywords}

{score_text}

COMPLIANCE RESULT:
{json.dumps(compliance, ensure_ascii=False)}

AUDIENCE MODE:
{audience_mode}

COST MODE:
{cost_mode}

Return this exact JSON structure:
{{
  "compliance_summary": {{
    "safe_to_generate": true,
    "risk_level": "low",
    "notes": []
  }},
  "decision_inputs": {{
    "recommended_generation_mode": "text_to_video",
    "fallback_generation_mode": "image_only",
    "reason": []
  }},
  "creative_brief": {{
    "idea_summary": "",
    "viral_angle": "",
    "emotional_hook": "",
    "retention_mechanism": "",
    "loop_mechanism": "",
    "why_people_will_rewatch": "",
    "visual_formula": "endless_loop"
  }},
  "image_package": {{
    "should_generate": true,
    "image_prompt": "",
    "negative_prompt": "",
    "style_notes": ""
  }},
  "video_package": {{
    "should_generate_video_now": false,
    "video_prompt_text_to_video": "",
    "video_prompt_image_to_video": "",
    "recommended_duration_seconds": 10,
    "aspect_ratio": "9:16",
    "motion_notes": "",
    "negative_prompt": ""
  }},
  "storyboard": [
    {{
      "scene": 1,
      "time": "0-2s",
      "purpose": "hook",
      "visual": "",
      "camera_motion": "",
      "text_overlay": ""
    }},
    {{
      "scene": 2,
      "time": "2-7s",
      "purpose": "loop build",
      "visual": "",
      "camera_motion": "",
      "text_overlay": ""
    }},
    {{
      "scene": 3,
      "time": "7-10s",
      "purpose": "payoff and seamless loop",
      "visual": "",
      "camera_motion": "",
      "text_overlay": ""
    }}
  ],
  "captions": {{
    "arabic": "",
    "english": ""
  }},
  "hashtags": {{
    "arabic": [],
    "english": []
  }},
  "quality_checklist": {{
    "first_two_seconds_hook": true,
    "loop_ready": true,
    "safe_for_islamic_filter": true,
    "safe_for_egyptian_legal_filter": true,
    "no_real_faces": true,
    "no_brands": true,
    "vertical_9_16": true,
    "simple_visual_focus": true,
    "low_cost_ready": true
  }},
  "cost_notes": {{
    "estimated_cost_level": "low",
    "paid_video_required": false,
    "recommendation": ""
  }}
}}"""

    async def _call_gemini(self, prompt: str) -> dict[str, Any]:
        if not self.api_key:
            logger.warning("Gemini API key not configured. Using fallback creative package.")
            return {}

        url = f"{self.GEMINI_API_URL}/{self.model}:generateContent"
        params = {"key": self.api_key}
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.65,
                "topP": 0.9,
                "maxOutputTokens": 2500,
                "responseMimeType": "application/json",
            },
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(url, params=params, json=payload) as resp:
                if resp.status != 200:
                    error_text = await resp.text()
                    logger.error(f"Gemini API error {resp.status}: {error_text[:300]}")
                    return {}

                data = await resp.json()
                candidates = data.get("candidates", [])
                if not candidates:
                    return {}

                text = (
                    candidates[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "{}")
                )

                try:
                    text = text.strip()
                    if text.startswith("```"):
                        text = text.split("\n", 1)[-1]
                    if text.endswith("```"):
                        text = text.rsplit("```", 1)[0]
                    return json.loads(text.strip())
                except json.JSONDecodeError:
                    logger.error("Failed to parse Super Creative Engine JSON response.")
                    return {}

    def _fallback_package(
        self,
        trend: Any,
        compliance: dict[str, Any],
        cost_mode: str,
    ) -> dict[str, Any]:
        title = getattr(trend, "title", "Untitled trend")

        return {
            "compliance_summary": {
                "safe_to_generate": bool(compliance.get("passed", True)),
                "risk_level": compliance.get("risk_level", "unknown"),
                "notes": compliance.get("rejection_reasons", []),
            },
            "decision_inputs": {
                "recommended_generation_mode": "image_only" if cost_mode == "cheap" else "text_to_video",
                "fallback_generation_mode": "image_only",
                "reason": ["Fallback package generated without AI response."],
            },
            "creative_brief": {
                "idea_summary": f"Safe abstract visual inspired by: {title}",
                "viral_angle": "Simple loop-based visual with curiosity and satisfying motion.",
                "emotional_hook": "Curiosity and visual satisfaction.",
                "retention_mechanism": "Continuous motion and seamless loop.",
                "loop_mechanism": "Start and end frames visually match.",
                "why_people_will_rewatch": "The motion feels continuous and satisfying.",
                "visual_formula": "endless_loop",
            },
            "image_package": {
                "should_generate": True,
                "image_prompt": (
                    f"Safe abstract social media visual inspired by '{title}'. "
                    "No people, no faces, no brands, no dangerous actions. "
                    "Bright clean composition, simple objects, satisfying loop-ready design."
                ),
                "negative_prompt": "people, faces, celebrities, brands, logos, politics, danger, blood, horror",
                "style_notes": "family-safe, simple, colorful, loop-ready",
            },
            "video_package": {
                "should_generate_video_now": False,
                "video_prompt_text_to_video": (
                    f"Create a 9:16 short loop video inspired by '{title}'. "
                    "Use abstract objects, smooth motion, satisfying repetition, no people, no brands."
                ),
                "video_prompt_image_to_video": (
                    "Animate the image with smooth seamless loop motion, subtle camera movement, "
                    "and satisfying repeated transformation."
                ),
                "recommended_duration_seconds": 10,
                "aspect_ratio": "9:16",
                "motion_notes": "smooth loop, simple movement, no sudden scary effects",
                "negative_prompt": "people, faces, logos, politics, danger, blood, horror",
            },
            "storyboard": [
                {
                    "scene": 1,
                    "time": "0-2s",
                    "purpose": "hook",
                    "visual": "A simple abstract object begins a satisfying motion.",
                    "camera_motion": "gentle push-in",
                    "text_overlay": "شوف الحركة دي",
                },
                {
                    "scene": 2,
                    "time": "2-7s",
                    "purpose": "loop build",
                    "visual": "The motion repeats with a small transformation.",
                    "camera_motion": "smooth tracking",
                    "text_overlay": "",
                },
                {
                    "scene": 3,
                    "time": "7-10s",
                    "purpose": "payoff and seamless loop",
                    "visual": "The final frame returns naturally to the first frame.",
                    "camera_motion": "subtle reset",
                    "text_overlay": "",
                },
            ],
            "captions": {
                "arabic": "فكرة بسيطة… بس هتلاقي نفسك بتعيدها أكتر من مرة 👀",
                "english": "A simple visual loop you may want to watch twice 👀",
            },
            "hashtags": {
                "arabic": ["#مشاهدة", "#فيديو_قصير", "#لوب", "#محتوى_آمن"],
                "english": ["#Loop", "#Shorts", "#Satisfying", "#Viral"],
            },
            "quality_checklist": {
                "first_two_seconds_hook": True,
                "loop_ready": True,
                "safe_for_islamic_filter": True,
                "safe_for_egyptian_legal_filter": True,
                "no_real_faces": True,
                "no_brands": True,
                "vertical_9_16": True,
                "simple_visual_focus": True,
                "low_cost_ready": True,
            },
            "cost_notes": {
                "estimated_cost_level": "low",
                "paid_video_required": False,
                "recommendation": "Generate image/brief first. Delay paid video until approval.",
            },
        }