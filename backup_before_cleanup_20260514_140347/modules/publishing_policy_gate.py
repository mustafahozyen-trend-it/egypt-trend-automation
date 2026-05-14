from __future__ import annotations

from typing import Any

from src.modules.logger import get_logger
from src.modules.spam_guard import SpamGuard

logger = get_logger("publishing_policy_gate")


class PublishingPolicyGate:
    def __init__(self) -> None:
        self.spam_guard = SpamGuard()

    def evaluate(
        self,
        *,
        candidate: dict[str, Any],
        history: list[dict[str, Any]],
        quality_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        quality_context = quality_context or {}

        issues: list[str] = []
        warnings: list[str] = []

        spam_result = self.spam_guard.check(candidate=candidate, history=history)

        if spam_result["decision"] == "block":
            issues.extend(spam_result.get("issues", []))

        if spam_result["decision"] == "hold_for_review":
            warnings.extend(spam_result.get("issues", []))
            warnings.extend(spam_result.get("warnings", []))

        quality_result = self._check_quality(quality_context)
        if not quality_result["passed"]:
            issues.extend(quality_result["issues"])

        approval_result = self._check_human_approval(candidate)
        if not approval_result["passed"]:
            warnings.append("human_approval_required")

        decision = "allow"
        required_action = "none"

        if issues:
            decision = "reject"
            required_action = "fix_or_regenerate"
        elif warnings:
            decision = "hold_for_human_review"
            required_action = "approve_publish"

        result = {
            "decision": decision,
            "required_action": required_action,
            "issues": issues,
            "warnings": warnings,
            "spam_result": spam_result,
            "quality_result": quality_result,
            "approval_result": approval_result,
        }

        logger.info(f"PublishingPolicyGate: decision={decision}")
        return result

    def _check_quality(self, quality_context: dict[str, Any]) -> dict[str, Any]:
        issues: list[str] = []

        hook_score = float(quality_context.get("hook_score", 0) or 0)
        fusion_score = float(quality_context.get("fusion_score", 0) or 0)
        visual_score = float(quality_context.get("visual_score", 0) or 0)
        retention_score = float(quality_context.get("retention_score", 0) or 0)

        if hook_score and hook_score < 7:
            issues.append("hook_score_below_threshold")

        if fusion_score and fusion_score < 7:
            issues.append("fusion_score_below_threshold")

        if visual_score and visual_score < 7:
            issues.append("visual_score_below_threshold")

        if retention_score and retention_score < 7:
            issues.append("retention_score_below_threshold")

        return {
            "passed": not issues,
            "issues": issues,
        }

    def _check_human_approval(self, candidate: dict[str, Any]) -> dict[str, Any]:
        if candidate.get("requires_human_approval", True) and not candidate.get("human_approved", False):
            return {
                "passed": False,
                "reason": "human_approval_required",
            }

        return {
            "passed": True,
            "reason": "",
        }