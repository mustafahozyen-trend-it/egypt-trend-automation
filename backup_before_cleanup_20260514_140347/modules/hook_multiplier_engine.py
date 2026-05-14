from __future__ import annotations

from typing import Any

from src.modules.logger import get_logger

logger = get_logger("hook_multiplier")


class HookMultiplierEngine:
    def __init__(self, min_score: float = 7.0) -> None:
        self.min_score = min_score

    def generate(self, idea: dict[str, Any], fusion: dict[str, Any] | None = None) -> dict[str, Any]:
        fusion = fusion or {}

        idea_title = str(idea.get("idea_title", ""))
        trigger = str(idea.get("primary_trigger", idea.get("human_trigger", "curiosity")))
        visual_hook = str(fusion.get("visual_hook", idea.get("visual_core", "")))
        open_loop = str(fusion.get("open_loop_question", ""))

        hooks = [
            self._make_hook("curiosity", f"استنى... {open_loop or 'فيه حاجة غريبة هتحصل'}"),
            self._make_hook("surprise", "مستحيل تتوقع اللي هيحصل دلوقتي"),
            self._make_hook("visual", "ركز في التفصيلة دي"),
            self._make_hook("loop", "هتعيد اللقطة دي مرتين"),
            self._make_hook("relatable", "ده بيحصل أكتر مما تتخيل"),
            self._make_hook("challenge", "خمن النتيجة قبل ما تظهر"),
            self._make_hook("cinematic", "المشهد ده هيقلب فجأة"),
        ]

        scored_hooks = []
        for hook in hooks:
            score = self._score_hook(hook, trigger, visual_hook)
            hook["score"] = score
            hook["decision"] = "approve" if score >= self.min_score else "weak"
            scored_hooks.append(hook)

        scored_hooks.sort(key=lambda x: x["score"], reverse=True)

        result = {
            "idea_title": idea_title,
            "trigger": trigger,
            "hooks": scored_hooks,
            "best_hook": scored_hooks[0] if scored_hooks else {},
            "top_3": scored_hooks[:3],
            "decision": "approve" if scored_hooks and scored_hooks[0]["score"] >= self.min_score else "needs_work",
        }

        logger.info(
            f"Hook Multiplier: decision={result['decision']} "
            f"best_score={result['best_hook'].get('score')}"
        )

        return result

    def _make_hook(self, hook_type: str, text: str) -> dict[str, Any]:
        return {
            "type": hook_type,
            "text": text,
            "length_words": len(text.split()),
        }

    def _score_hook(self, hook: dict[str, Any], trigger: str, visual_hook: str) -> float:
        score = 5.0
        text = str(hook.get("text", ""))
        hook_type = str(hook.get("type", ""))

        if hook_type in {"curiosity", "surprise", "visual", "loop"}:
            score += 1.5

        if trigger in hook_type or hook_type in trigger:
            score += 1.0

        if "استنى" in text or "ركز" in text or "خمن" in text:
            score += 1.0

        if visual_hook:
            score += 0.5

        if len(text.split()) <= 8:
            score += 1.0
        else:
            score -= 0.5

        return min(round(score, 2), 10.0)