from __future__ import annotations

from typing import Any

from src.modules.logger import get_logger

logger = get_logger("account_director")


class AccountDirector:
    """High-level account operations director.

    Decides:
    - publish / hold / revise
    - best platform
    - whether human attention is required
    """

    def decide(
        self,
        *,
        platform_recommendation: dict[str, Any],
        publishing_policy: dict[str, Any] | None = None,
        account_health: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        publishing_policy = publishing_policy or {}
        account_health = account_health or {}

        issues: list[str] = []
        warnings: list[str] = []

        best_platform = platform_recommendation.get("best_platform", "")

        if not best_platform:
            issues.append("no_safe_platform")

        if publishing_policy.get("decision") == "reject":
            issues.append("publishing_policy_rejected")

        if publishing_policy.get("decision") == "hold_for_human_review":
            warnings.append("publishing_policy_requires_review")

        if account_health.get("status") in {"warning", "restricted", "blocked"}:
            issues.append(f"account_health_{account_health.get('status')}")

        decision = "publish_to_queue"
        required_action = "none"

        if issues:
            decision = "hold"
            required_action = "fix_issues"
        elif warnings:
            decision = "needs_human_review"
            required_action = "approve_publish"

        result = {
            "decision": decision,
            "required_action": required_action,
            "best_platform": best_platform,
            "issues": issues,
            "warnings": warnings,
            "platform_recommendation": platform_recommendation,
            "publishing_policy": publishing_policy,
            "account_health": account_health,
            "summary": self._summary(decision, best_platform, issues, warnings),
        }

        logger.info(f"AccountDirector: decision={decision} platform={best_platform}")
        return result

    def _summary(
        self,
        decision: str,
        best_platform: str,
        issues: list[str],
        warnings: list[str],
    ) -> str:
        if decision == "publish_to_queue":
            return f"Ready for publishing queue. Best platform: {best_platform}."

        if decision == "needs_human_review":
            return f"Needs human approval before publishing. Warnings: {', '.join(warnings)}"

        return f"Hold publishing. Issues: {', '.join(issues)}"