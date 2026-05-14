from __future__ import annotations

from typing import Any

from src.modules.logger import get_logger

logger = get_logger("fusion_engine")


class FusionEngine:
    """Visual + Retention Fusion Engine.

    This engine evaluates whether a high-reach idea can become:
    - a strong first image/frame
    - a 30-second short-form scene
    - a loopable visual story
    """

    def __init__(
        self,
        min_visual_score: float = 7.0,
        min_retention_score: float = 7.0,
        min_fusion_score: float = 7.0,
    ) -> None:
        self.min_visual_score = min_visual_score
        self.min_retention_score = min_retention_score
        self.min_fusion_score = min_fusion_score

    def analyze(self, idea: dict[str, Any]) -> dict[str, Any]:
        idea = idea or {}

        visual_score = self._score_visual_strength(idea)
        retention_score = self._score_retention_strength(idea)
        fusion_score = round((visual_score * 0.5) + (retention_score * 0.5), 2)

        visual_hook = self._build_visual_hook(idea)
        open_loop_question = self._build_open_loop_question(idea)
        scene_sequence = self._build_scene_sequence(idea)
        twist = self._build_twist(idea)
        loop_design = self._build_loop_design(idea)

        weak_points = self._detect_weak_points(
            idea=idea,
            visual_score=visual_score,
            retention_score=retention_score,
            fusion_score=fusion_score,
        )

        fixes = self._suggest_fixes(weak_points)

        decision = "approve"
        if (
            visual_score < self.min_visual_score
            or retention_score < self.min_retention_score
            or fusion_score < self.min_fusion_score
        ):
            decision = "reject"

        result = {
            "idea_title": idea.get("idea_title", ""),
            "visual_hook": visual_hook,
            "open_loop_question": open_loop_question,
            "scene_sequence": scene_sequence,
            "twist": twist,
            "loop_design": loop_design,
            "visual_score": visual_score,
            "retention_score": retention_score,
            "fusion_score": fusion_score,
            "decision": decision,
            "weak_points": weak_points,
            "fixes": fixes,
        }

        logger.info(
            f"Fusion analysis: decision={decision} "
            f"visual={visual_score} retention={retention_score} fusion={fusion_score}"
        )

        return result

    def _score_visual_strength(self, idea: dict[str, Any]) -> float:
        score = 0.0

        visual_core = str(idea.get("visual_core", "")).strip()
        one_image_scene = str(idea.get("one_image_scene", "")).strip()
        stop_power = str(idea.get("stop_power", "")).strip()
        primary_trigger = str(idea.get("primary_trigger", idea.get("human_trigger", ""))).lower()
        loop_logic = str(idea.get("loop_logic", "")).strip()

        if visual_core:
            score += 2.0

        if one_image_scene:
            score += 2.0

        if stop_power:
            score += 1.5

        if primary_trigger in {
            "curiosity",
            "surprise",
            "visual_satisfaction",
            "humor",
            "relatability",
        }:
            score += 1.5

        if loop_logic:
            score += 1.0

        if self._contains_visual_motion(idea):
            score += 1.0

        if self._contains_clear_focus(idea):
            score += 1.0

        return min(round(score, 2), 10.0)

    def _score_retention_strength(self, idea: dict[str, Any]) -> float:
        score = 0.0

        retention_reason = str(idea.get("retention_reason", "")).strip()
        replay_reason = str(idea.get("replay_reason", "")).strip()
        cinematic_30s = str(idea.get("cinematic_30s", "")).strip()
        comment_reason = str(idea.get("comment_reason", "")).strip()
        share_reason = str(idea.get("share_reason", "")).strip()
        loop_logic = str(idea.get("loop_logic", "")).strip()

        if retention_reason:
            score += 2.0

        if replay_reason:
            score += 1.5

        if cinematic_30s:
            score += 2.0

        if comment_reason:
            score += 1.0

        if share_reason:
            score += 1.0

        if loop_logic:
            score += 1.5

        if self._has_progressive_structure(cinematic_30s):
            score += 1.0

        return min(round(score, 2), 10.0)

    def _build_visual_hook(self, idea: dict[str, Any]) -> str:
        visual_core = str(idea.get("visual_core", "")).strip()
        one_image_scene = str(idea.get("one_image_scene", "")).strip()
        stop_power = str(idea.get("stop_power", "")).strip()

        if one_image_scene:
            return one_image_scene

        if visual_core and stop_power:
            return f"{visual_core} — {stop_power}"

        if visual_core:
            return visual_core

        return "لقطة واحدة واضحة بعنصر رئيسي قوي في منتصف الكادر."

    def _build_open_loop_question(self, idea: dict[str, Any]) -> str:
        stop_power = str(idea.get("stop_power", "")).strip()
        retention_reason = str(idea.get("retention_reason", "")).strip()

        if stop_power:
            return f"إيه اللي هيحصل بعد المشهد ده؟"

        if retention_reason:
            return "هل النتيجة هتطلع زي المتوقع؟"

        return "ما السر وراء هذا المشهد؟"

    def _build_scene_sequence(self, idea: dict[str, Any]) -> list[dict[str, str]]:
        cinematic_30s = str(idea.get("cinematic_30s", "")).strip()
        visual_core = str(idea.get("visual_core", "")).strip()
        twist = self._build_twist(idea)
        loop_design = self._build_loop_design(idea)

        return [
            {
                "time": "0-3s",
                "goal": "visual_hook",
                "scene": self._build_visual_hook(idea),
                "camera": "close vertical framing, clear subject",
                "text_overlay": self._build_open_loop_question(idea),
            },
            {
                "time": "3-8s",
                "goal": "setup",
                "scene": visual_core or "تقديم العنصر الرئيسي والحركة الغريبة.",
                "camera": "slow push-in",
                "text_overlay": "استنى وشوف...",
            },
            {
                "time": "8-15s",
                "goal": "build_up",
                "scene": cinematic_30s or "تصعيد بصري تدريجي مع حركة أو تحول واضح.",
                "camera": "controlled movement with increasing tension",
                "text_overlay": "لسه المفاجأة جاية",
            },
            {
                "time": "15-23s",
                "goal": "twist",
                "scene": twist,
                "camera": "quick reveal cut",
                "text_overlay": "محدش توقع ده",
            },
            {
                "time": "23-30s",
                "goal": "payoff_loop",
                "scene": loop_design,
                "camera": "match-cut back to first frame",
                "text_overlay": "شفت اللي حصل؟",
            },
        ]

    def _build_twist(self, idea: dict[str, Any]) -> str:
        primary_trigger = str(idea.get("primary_trigger", idea.get("human_trigger", ""))).lower()
        replay_reason = str(idea.get("replay_reason", "")).strip()
        visual_core = str(idea.get("visual_core", "")).strip()

        if replay_reason:
            return f"النتيجة تكشف تفصيلة كانت موجودة من البداية: {replay_reason}"

        if primary_trigger == "surprise":
            return "النتيجة تظهر عكس التوقع تمامًا بطريقة آمنة ومضحكة."

        if primary_trigger == "humor":
            return "النهاية تتحول إلى لحظة كوميدية غير متوقعة."

        if visual_core:
            return f"العنصر الرئيسي يتحول أو يتصرف بطريقة غير متوقعة: {visual_core}"

        return "لحظة مفاجأة آمنة تكسر توقع المشاهد."

    def _build_loop_design(self, idea: dict[str, Any]) -> str:
        loop_logic = str(idea.get("loop_logic", "")).strip()

        if loop_logic:
            return loop_logic

        return "آخر لقطة تعود بصريًا إلى أول لقطة لصناعة إعادة مشاهدة طبيعية."

    def _detect_weak_points(
        self,
        *,
        idea: dict[str, Any],
        visual_score: float,
        retention_score: float,
        fusion_score: float,
    ) -> list[str]:
        weak_points: list[str] = []

        if visual_score < self.min_visual_score:
            weak_points.append("visual_score_below_threshold")

        if retention_score < self.min_retention_score:
            weak_points.append("retention_score_below_threshold")

        if fusion_score < self.min_fusion_score:
            weak_points.append("fusion_score_below_threshold")

        if not str(idea.get("visual_core", "")).strip():
            weak_points.append("missing_visual_core")

        if not str(idea.get("retention_reason", "")).strip():
            weak_points.append("missing_retention_reason")

        if not str(idea.get("loop_logic", "")).strip():
            weak_points.append("missing_loop_logic")

        if not str(idea.get("one_image_scene", "")).strip():
            weak_points.append("missing_one_image_scene")

        return weak_points

    def _suggest_fixes(self, weak_points: list[str]) -> list[str]:
        fixes: list[str] = []

        mapping = {
            "visual_score_below_threshold": "قوّي المشهد البصري بعنصر واحد واضح وتباين أعلى.",
            "retention_score_below_threshold": "أضف سؤال مفتوح وتصعيد تدريجي قبل النهاية.",
            "fusion_score_below_threshold": "اربط الصورة الأولى بسؤال واضح ونهاية loop.",
            "missing_visual_core": "حدد العنصر البصري الرئيسي في جملة واحدة.",
            "missing_retention_reason": "حدد لماذا سيكمل المشاهد حتى النهاية.",
            "missing_loop_logic": "اجعل آخر لقطة تعود لأول لقطة بصريًا.",
            "missing_one_image_scene": "اكتب وصف صورة واحدة قوية تمثل الفكرة.",
        }

        for point in weak_points:
            fixes.append(mapping.get(point, f"راجع النقطة الضعيفة: {point}"))

        return fixes

    def _contains_visual_motion(self, idea: dict[str, Any]) -> bool:
        text = " ".join(
            str(idea.get(key, ""))
            for key in ["visual_core", "one_image_scene", "cinematic_30s", "stop_power"]
        ).lower()

        motion_words = [
            "move",
            "motion",
            "transform",
            "fall",
            "jump",
            "shake",
            "explode",
            "turn",
            "loop",
            "يتحول",
            "يقع",
            "يهتز",
            "ينفجر",
            "يدور",
            "يتحرك",
            "يطلع",
        ]

        return any(word in text for word in motion_words)

    def _contains_clear_focus(self, idea: dict[str, Any]) -> bool:
        visual_core = str(idea.get("visual_core", "")).strip()
        one_image_scene = str(idea.get("one_image_scene", "")).strip()

        return bool(visual_core or one_image_scene)

    def _has_progressive_structure(self, cinematic_30s: str) -> bool:
        text = cinematic_30s.lower()

        markers = [
            "0-3",
            "3-8",
            "8-15",
            "15-23",
            "23-30",
            "hook",
            "setup",
            "build",
            "twist",
            "payoff",
            "تصعيد",
            "مفاجأة",
            "نهاية",
        ]

        return any(marker in text for marker in markers)