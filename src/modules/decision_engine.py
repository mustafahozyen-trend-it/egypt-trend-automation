"""Decision Engine.

Chooses the best production path:
- text_to_video
- image_to_video
- image_only
- reject
- manual_review

Compatible with pipeline.py call:
decision = self.decision_engine.decide(
    trend=selected.trend,
    compliance=compliance_result.to_dict(),
    creative_package=creative_package,
    performance_summary=None,
    mode="cheap",
)
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class ProductionDecision:
    mode: str
    confidence: float
    reason: list[str]
    fallback: str
    requires_paid_confirmation: bool
    estimated_cost_level: str
    manual_override: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class DecisionEngine:
    def __init__(
        self,
        cost_mode: str = "cheap",
        paid_calls_allowed: bool = False,
    ) -> None:
        self.cost_mode = cost_mode
        self.paid_calls_allowed = paid_calls_allowed

    def decide(
        self,
        trend: Any | None = None,
        compliance: dict[str, Any] | None = None,
        creative_package: dict[str, Any] | None = None,
        performance_summary: dict[str, Any] | None = None,
        mode: str | None = None,
        scored_trend: Any | None = None,
    ) -> ProductionDecision:
        compliance = compliance or {}
        creative_package = creative_package or {}
        performance_summary = performance_summary or {}

        active_cost_mode = mode or self.cost_mode

        if not compliance.get("passed", True):
            return ProductionDecision(
                mode="reject",
                confidence=0.95,
                reason=[
                    "Strict compliance failed.",
                    *compliance.get("rejection_reasons", []),
                ],
                fallback="manual_review",
                requires_paid_confirmation=False,
                estimated_cost_level="none",
            )

        score = getattr(scored_trend, "score", None)
        visual_score = float(getattr(score, "visual_potential_score", 0.5) or 0.5)
        virality_score = float(getattr(score, "virality_score", 0.5) or 0.5)
        memeability_score = float(getattr(score, "memeability_score", 0.5) or 0.5)

        loop_score = float(compliance.get("loop_suitability_score", 0.6) or 0.6)
        cost_score = float(compliance.get("cost_efficiency_score", 0.7) or 0.7)
        simplicity_score = float(compliance.get("visual_simplicity_score", 0.7) or 0.7)

        decision_inputs = creative_package.get("decision_inputs", {})
        ai_recommendation = decision_inputs.get("recommended_generation_mode", "")

        reasons: list[str] = []

        if ai_recommendation:
            reasons.append(f"Creative engine recommended: {ai_recommendation}")

        if performance_summary:
            best_formula = performance_summary.get("best_formula")
            if best_formula:
                reasons.append(f"Past performance favors: {best_formula}")

        image_to_video_score = (
            0.35 * loop_score
            + 0.25 * visual_score
            + 0.20 * simplicity_score
            + 0.10 * memeability_score
            + 0.10 * cost_score
        )

        text_to_video_score = (
            0.30 * virality_score
            + 0.25 * cost_score
            + 0.20 * simplicity_score
            + 0.15 * visual_score
            + 0.10 * memeability_score
        )

        image_only_score = (
            0.40 * cost_score
            + 0.25 * visual_score
            + 0.20 * simplicity_score
            + 0.15 * loop_score
        )

        if ai_recommendation == "image_to_video":
            image_to_video_score += 0.15
        elif ai_recommendation == "text_to_video":
            text_to_video_score += 0.15
        elif ai_recommendation == "image_only":
            image_only_score += 0.15

        if active_cost_mode == "cheap":
            text_to_video_score -= 0.10
            image_to_video_score -= 0.15
            image_only_score += 0.15
            reasons.append("Cheap mode active: paid video paths are penalized.")

        if active_cost_mode == "premium":
            image_to_video_score += 0.10
            text_to_video_score += 0.10
            reasons.append("Premium mode active: video paths are allowed if paid calls are approved.")

        if not self.paid_calls_allowed:
            reasons.append("Paid calls are not allowed without approval.")

        if loop_score >= 0.75 and visual_score >= 0.60:
            reasons.append("High loop and visual scores favor image-to-video.")

        if cost_score >= 0.70 and simplicity_score >= 0.70:
            reasons.append("Simple low-cost idea is suitable for cheaper production.")

        scores = {
            "image_to_video": image_to_video_score,
            "text_to_video": text_to_video_score,
            "image_only": image_only_score,
        }

        selected_mode = max(scores, key=scores.get)
        confidence = min(0.95, max(0.50, scores[selected_mode]))

        if selected_mode == "image_only":
            estimated_cost_level = "low"
        elif selected_mode == "text_to_video":
            estimated_cost_level = "medium"
        else:
            estimated_cost_level = "medium"

        if not self.paid_calls_allowed and selected_mode in {"image_to_video", "text_to_video"}:
            return ProductionDecision(
                mode="image_only",
                confidence=0.80,
                reason=[
                    *reasons,
                    f"Selected '{selected_mode}' internally, but paid calls are blocked.",
                    "Using image_only until paid video approval is granted.",
                ],
                fallback=selected_mode,
                requires_paid_confirmation=True,
                estimated_cost_level="low",
            )

        requires_paid = selected_mode in {"image_to_video", "text_to_video"}

        return ProductionDecision(
            mode=selected_mode,
            confidence=confidence,
            reason=reasons or ["Selected based on compliance, cost, loop, and visual scores."],
            fallback="image_only",
            requires_paid_confirmation=requires_paid,
            estimated_cost_level=estimated_cost_level,
        )