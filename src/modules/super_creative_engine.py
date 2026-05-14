"""Super Creative Engine using OpenAI Responses API."""

from __future__ import annotations

import json
import os
from typing import Any

import aiohttp

from src.modules.config_manager import get_config
from src.modules.logger import get_logger

logger = get_logger("super_creative_engine")


class SuperCreativeEngine:
    OPENAI_API_URL = "https://api.openai.com/v1/responses"

    def __init__(self) -> None:
        self.config = get_config()
        self.api_key = os.environ.get("OPENAI_API_KEY", "") or self.config.get("openai.api_key", "")
        self.model = self.config.get("openai.model", "gpt-4.1-mini")

    async def generate_package(
        self,
        trend: Any,
        scored_trend: Any | None = None,
        compliance: dict[str, Any] | None = None,
        audience_mode: str = "family_safe_general",
        cost_mode: str = "cheap",
    ) -> dict[str, Any]:
        compliance = compliance or {}

        prompt = self._build_prompt(
            trend=trend,
            scored_trend=scored_trend,
            compliance=compliance,
            audience_mode=audience_mode,
            cost_mode=cost_mode,
        )

        response = await self._call_openai(prompt)

        if response:
            return self._normalize_package(response, trend, compliance, cost_mode)

        logger.warning("Using fallback Super Creative package.")
        return self._fallback_package(trend, compliance, cost_mode)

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
Scores:
- Virality: {getattr(score, "virality_score", 0):.2f}
- Egypt relevance: {getattr(score, "egypt_relevance_score", 0):.2f}
- Visual potential: {getattr(score, "visual_potential_score", 0):.2f}
- Memeability: {getattr(score, "memeability_score", 0):.2f}
"""

        return f"""
Create a complete safe creative package for a short-form video automation system.

Rules:
- Strict Islamic compliance.
- Strict Egyptian legal compliance.
- No sexualized content, dating, alcohol, drugs, gambling, religious disrespect, LGBTQ promotion, magic, dangerous challenges, politics, defamation, privacy risks, real people, celebrities, brands, copyrighted characters, unsafe experiments, medical/financial misinformation.
- If the trend is risky, transform it into a safe abstract visual idea.
- Prefer simple, loop-ready, satisfying, curiosity-driven visuals.
- Do not target children directly. Use family-safe/general audience framing.
- Optimize for replay, retention, and low production cost.
- No real faces, real people, logos, brands, politics, horror, blood, unsafe actions.

Trend:
Title: {title}
Description: {description}
Why trending: {why_trending}
Keywords: {keywords}

{score_text}

Compliance:
{json.dumps(compliance, ensure_ascii=False, default=str)}

Audience mode: {audience_mode}
Cost mode: {cost_mode}
""".strip()

    async def _call_openai(self, prompt: str) -> dict[str, Any]:
        if not self.api_key:
            logger.warning("OPENAI_API_KEY not configured. Using fallback creative package.")
            return {}

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.model,
            "input": prompt,
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "super_creative_package",
                    "strict": True,
                    "schema": self._json_schema(),
                }
            },
            "max_output_tokens": 2200,
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(self.OPENAI_API_URL, headers=headers, json=payload) as resp:
                raw_text = await resp.text()

                if resp.status != 200:
                    logger.error(f"OpenAI API error {resp.status}: {raw_text[:500]}")
                    return {}

                try:
                    data = json.loads(raw_text)
                except json.JSONDecodeError:
                    logger.error("OpenAI response was not valid JSON.")
                    return {}

                output_text = self._extract_output_text(data)

                if not output_text:
                    logger.error("OpenAI response contained no output text.")
                    return {}

                try:
                    parsed = json.loads(output_text)
                    return parsed if isinstance(parsed, dict) else {}
                except json.JSONDecodeError:
                    logger.error("Failed to parse OpenAI structured JSON output.")
                    logger.debug(f"Raw OpenAI output text: {output_text[:1000]}")
                    return {}

    def _extract_output_text(self, data: dict[str, Any]) -> str:
        if isinstance(data.get("output_text"), str):
            return data["output_text"]

        for item in data.get("output", []):
            if item.get("type") == "message":
                for content in item.get("content", []):
                    if content.get("type") in {"output_text", "text"}:
                        text = content.get("text", "")
                        if text:
                            return text

        return ""

    def _json_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "compliance_summary": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "safe_to_generate": {"type": "boolean"},
                        "risk_level": {"type": "string"},
                        "notes": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["safe_to_generate", "risk_level", "notes"],
                },
                "decision_inputs": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "recommended_generation_mode": {
                            "type": "string",
                            "enum": ["image_only", "text_to_video", "image_to_video", "manual_review"],
                        },
                        "fallback_generation_mode": {"type": "string"},
                        "reason": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["recommended_generation_mode", "fallback_generation_mode", "reason"],
                },
                "creative_brief": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "idea_summary": {"type": "string"},
                        "viral_angle": {"type": "string"},
                        "emotional_hook": {"type": "string"},
                        "retention_mechanism": {"type": "string"},
                        "loop_mechanism": {"type": "string"},
                        "why_people_will_rewatch": {"type": "string"},
                        "visual_formula": {"type": "string"},
                    },
                    "required": [
                        "idea_summary",
                        "viral_angle",
                        "emotional_hook",
                        "retention_mechanism",
                        "loop_mechanism",
                        "why_people_will_rewatch",
                        "visual_formula",
                    ],
                },
                "image_package": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "should_generate": {"type": "boolean"},
                        "image_prompt": {"type": "string"},
                        "negative_prompt": {"type": "string"},
                        "style_notes": {"type": "string"},
                    },
                    "required": ["should_generate", "image_prompt", "negative_prompt", "style_notes"],
                },
                "video_package": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "should_generate_video_now": {"type": "boolean"},
                        "video_prompt_text_to_video": {"type": "string"},
                        "video_prompt_image_to_video": {"type": "string"},
                        "recommended_duration_seconds": {"type": "integer"},
                        "aspect_ratio": {"type": "string"},
                        "motion_notes": {"type": "string"},
                        "negative_prompt": {"type": "string"},
                    },
                    "required": [
                        "should_generate_video_now",
                        "video_prompt_text_to_video",
                        "video_prompt_image_to_video",
                        "recommended_duration_seconds",
                        "aspect_ratio",
                        "motion_notes",
                        "negative_prompt",
                    ],
                },
                "storyboard": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "scene": {"type": "integer"},
                            "time": {"type": "string"},
                            "purpose": {"type": "string"},
                            "visual": {"type": "string"},
                            "camera_motion": {"type": "string"},
                            "text_overlay": {"type": "string"},
                        },
                        "required": ["scene", "time", "purpose", "visual", "camera_motion", "text_overlay"],
                    },
                },
                "captions": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "arabic": {"type": "string"},
                        "english": {"type": "string"},
                    },
                    "required": ["arabic", "english"],
                },
                "hashtags": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "arabic": {"type": "array", "items": {"type": "string"}},
                        "english": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["arabic", "english"],
                },
                "quality_checklist": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "first_two_seconds_hook": {"type": "boolean"},
                        "loop_ready": {"type": "boolean"},
                        "safe_for_islamic_filter": {"type": "boolean"},
                        "safe_for_egyptian_legal_filter": {"type": "boolean"},
                        "no_real_faces": {"type": "boolean"},
                        "no_brands": {"type": "boolean"},
                        "vertical_9_16": {"type": "boolean"},
                        "simple_visual_focus": {"type": "boolean"},
                        "low_cost_ready": {"type": "boolean"},
                    },
                    "required": [
                        "first_two_seconds_hook",
                        "loop_ready",
                        "safe_for_islamic_filter",
                        "safe_for_egyptian_legal_filter",
                        "no_real_faces",
                        "no_brands",
                        "vertical_9_16",
                        "simple_visual_focus",
                        "low_cost_ready",
                    ],
                },
                "cost_notes": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "estimated_cost_level": {"type": "string"},
                        "paid_video_required": {"type": "boolean"},
                        "recommendation": {"type": "string"},
                    },
                    "required": ["estimated_cost_level", "paid_video_required", "recommendation"],
                },
            },
            "required": [
                "compliance_summary",
                "decision_inputs",
                "creative_brief",
                "image_package",
                "video_package",
                "storyboard",
                "captions",
                "hashtags",
                "quality_checklist",
                "cost_notes",
            ],
        }

    def _normalize_package(
        self,
        package: dict[str, Any],
        trend: Any,
        compliance: dict[str, Any],
        cost_mode: str,
    ) -> dict[str, Any]:
        fallback = self._fallback_package(trend, compliance, cost_mode)

        def merge(default: Any, value: Any) -> Any:
            if isinstance(default, dict):
                result = dict(default)
                if isinstance(value, dict):
                    for key, default_value in default.items():
                        result[key] = merge(default_value, value.get(key))
                    for key, value_item in value.items():
                        if key not in result:
                            result[key] = value_item
                return result

            if isinstance(default, list):
                return value if isinstance(value, list) else default

            if value is None or value == "":
                return default

            return value

        return merge(fallback, package)

    def _fallback_package(
        self,
        trend: Any,
        compliance: dict[str, Any],
        cost_mode: str,
    ) -> dict[str, Any]:
        title = getattr(trend, "title", "Untitled trend")
        safe_to_generate = bool(compliance.get("passed", True))
        risk_level = compliance.get("risk_level", "low")

        return {
            "compliance_summary": {
                "safe_to_generate": safe_to_generate,
                "risk_level": risk_level,
                "notes": compliance.get("rejection_reasons", []),
            },
            "decision_inputs": {
                "recommended_generation_mode": "image_only" if cost_mode == "cheap" else "text_to_video",
                "fallback_generation_mode": "image_only",
                "reason": [
                    "Fallback package generated because OpenAI response was unavailable.",
                    "Cheap mode prefers low-cost production until paid video is approved.",
                ],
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
                "negative_prompt": (
                    "people, faces, celebrities, brands, logos, politics, danger, blood, horror, "
                    "sexual content, religious symbols, copyrighted characters, unsafe experiments"
                ),
                "style_notes": "family-safe, simple, colorful, loop-ready, clean composition",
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
                "negative_prompt": "people, faces, logos, politics, danger, blood, horror, sexual content",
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