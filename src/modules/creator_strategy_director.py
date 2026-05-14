from __future__ import annotations

from typing import Any

from src.modules.logger import get_logger

logger = get_logger("creator_strategy_director")


class CreatorStrategyDirector:
    """Channel-level creative strategy brain."""

    def decide_next_direction(
        self,
        *,
        performance_analysis: dict[str, Any] | None = None,
        platform_memory: dict[str, Any] | None = None,
        current_strategy: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        performance_analysis = performance_analysis or {}
        platform_memory = platform_memory or {}
        current_strategy = current_strategy or {}

        recommendations = performance_analysis.get("recommendations", []) or []
        global_learning = platform_memory.get("global_learning", {}) or {}

        best_hooks = global_learning.get("best_hook_types", [])
        weak_hooks = global_learning.get("weak_hook_types", [])
        best_visuals = global_learning.get("best_visual_styles", [])
        weak_visuals = global_learning.get("weak_visual_styles", [])

        direction = {
            "content_pillars": self._content_pillars(),
            "double_down": {
                "hook_types": best_hooks[:3],
                "visual_styles": best_visuals[:3],
            },
            "avoid": {
                "hook_types": weak_hooks[:3],
                "visual_styles": weak_visuals[:3],
            },
            "next_experiments": self._next_experiments(best_hooks, best_visuals),
            "strategic_notes": recommendations,
            "decision": "continue_with_learning",
        }

        logger.info("Creator strategy direction generated")
        return direction

    def _content_pillars(self) -> list[dict[str, str]]:
        return [
            {"pillar": "satisfying_visual_loops", "description": "مشاهد بصرية مريحة ومتكررة تصلح للـ loop."},
            {"pillar": "funny_safe_cartoon_moments", "description": "كوميديا آمنة عائلية بدون أشخاص حقيقيين أو سخرية مباشرة."},
            {"pillar": "curiosity_cinematic_scenes", "description": "مشهد غامض يفتح سؤال ثم يكشف twist."},
            {"pillar": "over_exaggerated_visual_surprise", "description": "مبالغة بصرية واضحة وتصرف غير متوقع آمن."},
        ]

    def _next_experiments(self, best_hooks: list[Any], best_visuals: list[Any]) -> list[dict[str, str]]:
        return [
            {"experiment": "hook_type_test", "hypothesis": "curiosity/surprise hooks will improve first-second retention.", "variable": "hook_type"},
            {"experiment": "visual_exaggeration_test", "hypothesis": "over-exaggerated visuals will increase stop-scroll and shares.", "variable": "visual_style"},
            {"experiment": "loop_ending_test", "hypothesis": "perfect loop endings will improve rewatch rate.", "variable": "loop_design"},
        ]