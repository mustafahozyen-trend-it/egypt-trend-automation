from __future__ import annotations

from typing import Any

from src.modules.logger import get_logger

logger = get_logger("scene_blueprint")


class SceneBlueprintEngine:
    def build(
        self,
        idea: dict[str, Any],
        fusion: dict[str, Any] | None = None,
        hook_result: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        fusion = fusion or {}
        hook_result = hook_result or {}

        best_hook = hook_result.get("best_hook", {})
        hook_text = best_hook.get("text") or "استنى وشوف اللي هيحصل"

        scene_sequence = fusion.get("scene_sequence") or self._fallback_sequence(idea, hook_text)

        blueprint = {
            "title": idea.get("idea_title", ""),
            "hook_text": hook_text,
            "first_frame": fusion.get("visual_hook") or idea.get("one_image_scene") or idea.get("visual_core", ""),
            "open_loop_question": fusion.get("open_loop_question") or "إيه اللي هيحصل؟",
            "scene_sequence": scene_sequence,
            "twist": fusion.get("twist") or "نتيجة غير متوقعة وآمنة",
            "loop_design": fusion.get("loop_design") or "آخر لقطة ترجع لأول لقطة بصريًا",
            "mood": self._detect_mood(idea),
            "style": "modern cinematic vertical short-form",
            "decision": "approve",
        }

        logger.info("Scene Blueprint generated")
        return blueprint

    def _fallback_sequence(self, idea: dict[str, Any], hook_text: str) -> list[dict[str, str]]:
        visual = str(idea.get("visual_core", "عنصر بصري واضح في منتصف الكادر"))

        return [
            {
                "time": "0-3s",
                "goal": "hook",
                "scene": visual,
                "camera": "close vertical framing",
                "text_overlay": hook_text,
            },
            {
                "time": "3-8s",
                "goal": "setup",
                "scene": "تقديم الفكرة بحركة بسيطة وواضحة",
                "camera": "slow push-in",
                "text_overlay": "استنى للنهاية",
            },
            {
                "time": "8-15s",
                "goal": "build_up",
                "scene": "تصعيد بصري تدريجي",
                "camera": "controlled movement",
                "text_overlay": "الموضوع بدأ يكبر",
            },
            {
                "time": "15-23s",
                "goal": "twist",
                "scene": "مفاجأة آمنة وغير متوقعة",
                "camera": "quick reveal cut",
                "text_overlay": "محدش توقع ده",
            },
            {
                "time": "23-30s",
                "goal": "loop",
                "scene": "النهاية تعود لأول لقطة",
                "camera": "match cut",
                "text_overlay": "عيدها تاني",
            },
        ]

    def _detect_mood(self, idea: dict[str, Any]) -> str:
        trigger = str(idea.get("primary_trigger", idea.get("human_trigger", ""))).lower()

        if "humor" in trigger or "relatable" in trigger:
            return "funny playful"
        if "surprise" in trigger:
            return "cinematic surprising"
        if "visual" in trigger:
            return "satisfying visual"
        return "curious playful"