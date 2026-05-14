from __future__ import annotations

from typing import Any

from src.modules.logger import get_logger

logger = get_logger("platform_recommendation_engine")


class PlatformRecommendationEngine:
    def recommend(
        self,
        *,
        platform_variants: dict[str, dict[str, Any]],
        platform_rule_results: dict[str, dict[str, Any]],
        performance_memory: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        performance_memory = performance_memory or {}

        recommendations: dict[str, dict[str, Any]] = {}

        for platform, variant in platform_variants.items():
            rules = platform_rule_results.get(platform, {})
            score = self._base_score(platform, rules, performance_memory)

            recommendations[platform] = {
                "platform": platform,
                "score": score,
                "decision": self._decision_from_score(score, rules),
                "reason": self._reason(platform, score, rules),
                "suggested_action": self._suggested_action(score, rules),
                "variant": variant,
            }

        best_platform = self._select_best(recommendations)

        result = {
            "best_platform": best_platform,
            "recommendations": recommendations,
            "summary": self._summary(recommendations, best_platform),
        }

        logger.info(f"PlatformRecommendationEngine: best={best_platform}")
        return result

    def _base_score(
        self,
        platform: str,
        rules: dict[str, Any],
        performance_memory: dict[str, Any],
    ) -> float:
        score = 7.0

        decision = rules.get("decision")
        issues = rules.get("issues", []) or []
        warnings = rules.get("warnings", []) or []

        if decision == "reject":
            score -= 4.0
        elif decision == "hold_for_review":
            score -= 1.5

        score -= len(issues) * 1.2
        score -= len(warnings) * 0.5

        memory = performance_memory.get(platform, {})
        if isinstance(memory, dict):
            score += float(memory.get("platform_boost", 0) or 0)

            recent_score = memory.get("recent_performance_score")
            if isinstance(recent_score, (int, float)):
                score += (float(recent_score) - 5.0) * 0.25

        return max(0.0, min(round(score, 2), 10.0))

    def _decision_from_score(self, score: float, rules: dict[str, Any]) -> str:
        if rules.get("decision") == "reject":
            return "do_not_publish"

        if score >= 8:
            return "recommended"

        if score >= 6.5:
            return "publish_with_review"

        return "hold"

    def _suggested_action(self, score: float, rules: dict[str, Any]) -> str:
        if rules.get("decision") == "reject":
            return "fix_platform_issues"

        if score >= 8:
            return "send_to_publishing_queue"

        if score >= 6.5:
            return "human_review_before_publish"

        return "hold_and_improve"

    def _reason(self, platform: str, score: float, rules: dict[str, Any]) -> str:
        issues = rules.get("issues", []) or []
        warnings = rules.get("warnings", []) or []

        if issues:
            return f"{platform} has blocking issues: {', '.join(issues[:3])}"

        if warnings:
            return f"{platform} needs review: {', '.join(warnings[:3])}"

        if score >= 8:
            return f"{platform} looks suitable for this content."

        return f"{platform} is acceptable but not strongest."

    def _select_best(self, recommendations: dict[str, dict[str, Any]]) -> str:
        allowed = {
            platform: data
            for platform, data in recommendations.items()
            if data.get("decision") != "do_not_publish"
        }

        if not allowed:
            return ""

        return max(allowed.items(), key=lambda item: item[1].get("score", 0))[0]

    def _summary(
        self,
        recommendations: dict[str, dict[str, Any]],
        best_platform: str,
    ) -> str:
        if not best_platform:
            return "No platform is currently safe to publish without fixes."

        best = recommendations.get(best_platform, {})
        return (
            f"Best platform: {best_platform}. "
            f"Decision: {best.get('decision')}. "
            f"Score: {best.get('score')}."
        )