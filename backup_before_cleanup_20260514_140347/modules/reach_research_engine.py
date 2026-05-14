from __future__ import annotations

import json
import os
from typing import Any

import aiohttp

from src.modules.config_manager import get_config
from src.modules.logger import get_logger
from src.utils.retry import retry_async

logger = get_logger("reach_research")


class ReachResearchEngine:
    OPENAI_API_URL = "https://api.openai.com/v1/chat/completions"

    def __init__(self) -> None:
        self.config = get_config()

        self.api_key = (
            os.getenv("OPENAI_API_KEY", "")
            or self.config.get("openai.api_key", "")
        ).strip()

        self.model = "gpt-4o-mini"

    @retry_async(max_attempts=3)
    async def generate_ideas(self, signal: str) -> list[dict[str, Any]]:
        prompt = self._build_prompt(signal)
        response = await self._call_openai(prompt)

        if not response:
            logger.warning("Fallback ideas used")
            return self._fallback(signal)

        ideas = response.get("ideas", [])
        if not isinstance(ideas, list) or not ideas:
            logger.warning("OpenAI response did not include valid ideas list")
            return self._fallback(signal)

        return ideas[:3]

    def _build_prompt(self, signal: str) -> str:
        return f"""
You are a High-Reach Content Intelligence Engine.

Your job is NOT to find surface-level trends.
Your job is to discover high-reach content ideas that can stop scrolling,
hold attention, trigger replay, drive comments, and create shares.

SIGNAL:
{signal}

Generate EXACTLY 3 high-reach ideas.

For each idea, deeply analyze:
- human_trigger
- primary_trigger
- secondary_trigger
- stop_power
- scroll_simulation
- retention_reason
- replay_reason
- comment_reason
- share_reason
- visual_core
- one_image_scene
- cinematic_30s
- loop_logic
- platform_fit
- series_potential
- safety_risks
- safety_fix
- effort_score
- impact_score
- roi_score
- reach_score
- confidence_score

Hard reject weak, generic, unsafe, or non-visual ideas.

STRICT SAFETY:
- No politics
- No religious controversy
- No real celebrities or public figures
- No brands/logos/copyrighted characters
- No dangerous challenges
- No medical or financial advice
- No direct targeting of children
- No bullying or mocking real people

Return STRICT JSON ONLY:

{{
  "ideas": [
    {{
      "idea_title": "",
      "human_trigger": "",
      "primary_trigger": "",
      "secondary_trigger": "",
      "stop_power": "",
      "scroll_simulation": {{
        "first_impression": "",
        "stop_reason": "",
        "fail_reason": ""
      }},
      "retention_reason": "",
      "replay_reason": "",
      "comment_reason": "",
      "share_reason": "",
      "visual_core": "",
      "one_image_scene": "",
      "cinematic_30s": "",
      "loop_logic": "",
      "platform_fit": "",
      "series_potential": "",
      "safety_risks": "",
      "safety_fix": "",
      "platform_risk": {{
        "tiktok": "low",
        "instagram": "low",
        "youtube": "low"
      }},
      "effort_score": 0,
      "impact_score": 0,
      "roi_score": 0,
      "reach_score": 0,
      "confidence_score": 0,
      "final_decision": "build"
    }}
  ]
}}
"""

    async def _call_openai(self, prompt: str) -> dict[str, Any]:
        if not self.api_key:
            logger.warning("No OpenAI key")
            return {}

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Return valid JSON only. No markdown. "
                        "No explanations outside the JSON object."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.7,
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.OPENAI_API_URL,
                headers=headers,
                json=payload,
            ) as resp:
                if resp.status != 200:
                    error_text = await resp.text()
                    logger.warning(f"OpenAI request failed: {error_text[:500]}")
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
            logger.warning(f"JSON parse failed: {e}")
            return {}

    def _fallback(self, signal: str) -> list[dict[str, Any]]:
        return [
            {
                "idea_title": f"{signal} - فكرة فضول بصري",
                "human_trigger": "curiosity",
                "primary_trigger": "curiosity",
                "secondary_trigger": "visual_satisfaction",
                "stop_power": "مشهد بصري غير متوقع يجعل المشاهد يسأل: ماذا سيحدث؟",
                "scroll_simulation": {
                    "first_impression": "عنصر بسيط يتحول بطريقة غير متوقعة",
                    "stop_reason": "التحول البصري واضح من أول ثانية",
                    "fail_reason": "قد تفشل لو كان الإيقاع بطيئًا",
                },
                "retention_reason": "المشاهد ينتظر نتيجة التحول حتى النهاية",
                "replay_reason": "النهاية يمكن ربطها بالبداية لصنع loop",
                "comment_reason": "المشاهدون يعلقون بتوقعاتهم أو بتجارب مشابهة",
                "share_reason": "الفكرة سهلة الإرسال لأنها مفهومة بسرعة",
                "visual_core": "عنصر واحد واضح في منتصف الكادر يتحول تدريجيًا",
                "one_image_scene": "صورة رأسية 9:16 لعنصر بسيط قبل لحظة التحول، إضاءة سينمائية وخلفية نظيفة",
                "cinematic_30s": "0-3s hook بصري، 3-8s setup، 8-15s build-up، 15-23s twist، 23-30s payoff loop",
                "loop_logic": "آخر لقطة تعود بصريًا لأول لقطة",
                "platform_fit": "TikTok / Reels / Shorts",
                "series_potential": "يمكن تحويلها لسلسلة تحولات بصرية يومية",
                "safety_risks": "",
                "safety_fix": "استخدام عناصر مجردة وآمنة بدون أشخاص أو شعارات",
                "platform_risk": {
                    "tiktok": "low",
                    "instagram": "low",
                    "youtube": "low",
                },
                "effort_score": 3,
                "impact_score": 8,
                "roi_score": 8,
                "reach_score": 8,
                "confidence_score": 7,
                "final_decision": "build",
            },
            {
                "idea_title": f"{signal} - فكرة كوميديا عائلية آمنة",
                "human_trigger": "humor",
                "primary_trigger": "relatability",
                "secondary_trigger": "humor",
                "stop_power": "موقف مألوف جدًا يظهر بشكل مبالغ فيه وآمن",
                "scroll_simulation": {
                    "first_impression": "مشهد يومي يشبه مواقف البيوت",
                    "stop_reason": "الناس تتوقف لأنها ترى نفسها في الموقف",
                    "fail_reason": "قد تفشل لو أصبحت النكتة مباشرة جدًا",
                },
                "retention_reason": "المشاهد ينتظر لحظة الـ punchline",
                "replay_reason": "توقيت النكتة يمكن أن يجعل الفيديو يعاد أكثر من مرة",
                "comment_reason": "المشاهدون يعلقون بمنشن لأصحابهم أو بمواقف مشابهة",
                "share_reason": "قابلة للإرسال للعائلة والأصدقاء",
                "visual_core": "مفارقة بصرية بين توقع بسيط ونتيجة مضحكة",
                "one_image_scene": "مشهد كرتوني آمن لعناصر منزلية بدون أشخاص حقيقيين، ألوان دافئة، تكوين واضح",
                "cinematic_30s": "0-3s موقف مألوف، 3-8s setup، 8-15s تصعيد، 15-23s punchline، 23-30s سؤال للتعليقات",
                "loop_logic": "soft loop باستخدام آخر تعليق يرجع للسؤال الأول",
                "platform_fit": "TikTok / Reels",
                "series_potential": "سلسلة مواقف بتحصل في كل بيت",
                "safety_risks": "احتمال سخرية من شخصيات حقيقية لو لم يتم تجريد المشهد",
                "safety_fix": "استخدام عناصر رمزية أو شخصيات غير واقعية وغير مشابهة لأشخاص حقيقيين",
                "platform_risk": {
                    "tiktok": "low",
                    "instagram": "low",
                    "youtube": "low",
                },
                "effort_score": 4,
                "impact_score": 8,
                "roi_score": 7,
                "reach_score": 8,
                "confidence_score": 7,
                "final_decision": "build",
            },
            {
                "idea_title": f"{signal} - فكرة مفاجأة سينمائية",
                "human_trigger": "surprise",
                "primary_trigger": "surprise",
                "secondary_trigger": "curiosity",
                "stop_power": "لقطة افتتاحية غامضة توحي أن شيئًا غير متوقع سيحدث",
                "scroll_simulation": {
                    "first_impression": "لقطة سينمائية غامضة وقوية",
                    "stop_reason": "الغموض البصري يخلق سؤالًا فوريًا",
                    "fail_reason": "قد تفشل لو لم يظهر payoff واضح",
                },
                "retention_reason": "المشاهد ينتظر الكشف النهائي",
                "replay_reason": "بعد معرفة النهاية، يريد الرجوع لرؤية التفاصيل المخفية",
                "comment_reason": "المشاهدون يناقشون هل لاحظوا التلميح من البداية",
                "share_reason": "تصلح كفيديو wow قصير يُرسل للآخرين",
                "visual_core": "تفصيلة صغيرة في المشهد تكشف المعنى في النهاية",
                "one_image_scene": "صورة سينمائية رأسية بتباين عالٍ، عنصر غامض في المقدمة وتفصيلة مخفية بالخلفية",
                "cinematic_30s": "0-3s mysterious hook، 3-8s clue، 8-15s tension، 15-23s reveal، 23-30s loop to first clue",
                "loop_logic": "perfect loop يكشف أن أول لقطة كانت تحمل الحل",
                "platform_fit": "TikTok / Reels / Shorts",
                "series_potential": "سلسلة: لاحظت التفصيلة؟",
                "safety_risks": "",
                "safety_fix": "الحفاظ على المشهد مجرد وآمن بدون عنف أو رعب",
                "platform_risk": {
                    "tiktok": "low",
                    "instagram": "low",
                    "youtube": "low",
                },
                "effort_score": 5,
                "impact_score": 9,
                "roi_score": 8,
                "reach_score": 9,
                "confidence_score": 8,
                "final_decision": "build",
            },
        ]