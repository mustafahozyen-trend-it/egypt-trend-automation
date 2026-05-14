"""Human Review Gate.

Decides whether the automation can continue automatically or must stop
and ask the human operator for approval.

This module does not call paid APIs.
It does not generate content.
It only evaluates:
- reach score
- confidence score
- safety/platform risk
- cost
- video usage
- publishing intent
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Literal


ReviewDecision = Literal[
    "auto_approve",
    "needs_human_review",
    "reject",
    "hold_for_cost_approval",
    "hold_for_video_approval",
    "hold_for_publish_approval",
]

RequiredAction = Literal[
    "none",
    "approve_idea",
    "reject_idea",
    "more_ideas",
    "change_angle",
    "approve_cost",
    "reject_cost",
    "approve_video",
    "reject_video",
    "approve_publish",
    "reject_publish",
]


@dataclass
class HumanReviewResult:
    decision: ReviewDecision
    required_action: RequiredAction
    reason: str
    stage: str
    run_id: str | None = None
    telegram_message: str = ""
    allowed_actions: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class HumanReviewGate:
    """Decision layer for human-in-the-loop control."""

    def __init__(
        self,
        review_dir: str | Path = "artifacts/review",
        min_reach_score: float = 7.0,
        min_confidence_score: float = 7.0,
        auto_allow_low_risk: bool = True,
    ) -> None:
        self.review_dir = Path(review_dir)
        self.review_dir.mkdir(parents=True, exist_ok=True)

        self.min_reach_score = min_reach_score
        self.min_confidence_score = min_confidence_score
        self.auto_allow_low_risk = auto_allow_low_risk

        self.pending_review_path = self.review_dir / "pending_review.json"
        self.approved_idea_path = self.review_dir / "approved_idea.json"
        self.rejected_items_path = self.review_dir / "rejected_items.json"

    def evaluate(
        self,
        *,
        stage: str,
        idea: dict[str, Any] | None = None,
        cost_estimate: float = 0.0,
        video_requested: bool = False,
        publish_requested: bool = False,
        run_id: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> HumanReviewResult:
        """Evaluate whether human approval is required."""

        idea = idea or {}
        context = context or {}

        reach_score = self._extract_number(
            idea,
            keys=["reach_score", "reach_potential_score"],
            default=0.0,
        )
        confidence_score = self._extract_number(
            idea,
            keys=["confidence_score", "confidence"],
            default=0.0,
        )

        risk_level = self._extract_risk_level(idea)
        final_decision = str(idea.get("final_decision", "")).lower().strip()

        if final_decision == "reject":
            return self._build_result(
                decision="reject",
                required_action="none",
                reason="Idea final_decision is reject.",
                stage=stage,
                run_id=run_id,
                idea=idea,
                context=context,
            )

        if cost_estimate > 0:
            return self._build_result(
                decision="hold_for_cost_approval",
                required_action="approve_cost",
                reason=f"Cost approval required. Estimated cost: {cost_estimate}",
                stage=stage,
                run_id=run_id,
                idea=idea,
                context=context,
                allowed_actions=["approve_cost", "reject_cost"],
            )

        if video_requested:
            return self._build_result(
                decision="hold_for_video_approval",
                required_action="approve_video",
                reason="Video generation requires human approval.",
                stage=stage,
                run_id=run_id,
                idea=idea,
                context=context,
                allowed_actions=["approve_video", "reject_video"],
            )

        if publish_requested:
            return self._build_result(
                decision="hold_for_publish_approval",
                required_action="approve_publish",
                reason="Publishing requires human approval.",
                stage=stage,
                run_id=run_id,
                idea=idea,
                context=context,
                allowed_actions=["approve_publish", "reject_publish"],
            )

        if risk_level in {"medium", "high", "critical"}:
            return self._build_result(
                decision="needs_human_review",
                required_action="approve_idea",
                reason=f"Risk level requires review: {risk_level}",
                stage=stage,
                run_id=run_id,
                idea=idea,
                context=context,
            )

        if reach_score and reach_score < self.min_reach_score:
            return self._build_result(
                decision="needs_human_review",
                required_action="approve_idea",
                reason=(
                    f"Reach score below threshold: "
                    f"{reach_score} < {self.min_reach_score}"
                ),
                stage=stage,
                run_id=run_id,
                idea=idea,
                context=context,
            )

        if confidence_score and confidence_score < self.min_confidence_score:
            return self._build_result(
                decision="needs_human_review",
                required_action="approve_idea",
                reason=(
                    f"Confidence score below threshold: "
                    f"{confidence_score} < {self.min_confidence_score}"
                ),
                stage=stage,
                run_id=run_id,
                idea=idea,
                context=context,
            )

        return self._build_result(
            decision="auto_approve",
            required_action="none",
            reason="Idea passed human review thresholds.",
            stage=stage,
            run_id=run_id,
            idea=idea,
            context=context,
            allowed_actions=[],
        )

    def create_pending_review(
        self,
        *,
        run_id: str,
        review_type: str,
        ideas: list[dict[str, Any]],
        reason: str,
        required_action: str = "approve_idea",
    ) -> dict[str, Any]:
        payload = {
            "run_id": run_id,
            "type": review_type,
            "status": "pending",
            "reason": reason,
            "required_action": required_action,
            "created_at": datetime.utcnow().isoformat(),
            "ideas": ideas,
            "commands": {
                "review": "/review ideas",
                "approve": "/approve idea <number>",
                "reject": "/reject idea <number>",
                "reject_all": "/reject all",
                "more": "/more ideas",
                "change_angle": "/change angle <comedy|cinematic|curiosity|visual>",
            },
        }

        self._write_json(self.pending_review_path, payload)
        return payload

    def approve_idea(self, idea_index: int) -> dict[str, Any]:
        pending = self.load_pending_review()
        if not pending:
            return {
                "success": False,
                "error": "No pending review found.",
            }

        ideas = pending.get("ideas", [])
        if idea_index < 1 or idea_index > len(ideas):
            return {
                "success": False,
                "error": f"Idea index out of range: {idea_index}",
            }

        approved = {
            "run_id": pending.get("run_id"),
            "approved_at": datetime.utcnow().isoformat(),
            "source_review": pending,
            "approved_idea_index": idea_index,
            "approved_idea": ideas[idea_index - 1],
        }

        self._write_json(self.approved_idea_path, approved)

        pending["status"] = "approved"
        pending["approved_idea_index"] = idea_index
        pending["updated_at"] = datetime.utcnow().isoformat()
        self._write_json(self.pending_review_path, pending)

        return {
            "success": True,
            "approved_idea": ideas[idea_index - 1],
            "approved_idea_index": idea_index,
        }

    def reject_idea(self, idea_index: int, reason: str = "") -> dict[str, Any]:
        pending = self.load_pending_review()
        if not pending:
            return {
                "success": False,
                "error": "No pending review found.",
            }

        ideas = pending.get("ideas", [])
        if idea_index < 1 or idea_index > len(ideas):
            return {
                "success": False,
                "error": f"Idea index out of range: {idea_index}",
            }

        rejected_item = {
            "rejected_at": datetime.utcnow().isoformat(),
            "run_id": pending.get("run_id"),
            "idea_index": idea_index,
            "reason": reason,
            "idea": ideas[idea_index - 1],
        }

        rejected_items = self.load_rejected_items()
        rejected_items.append(rejected_item)
        self._write_json(self.rejected_items_path, rejected_items)

        return {
            "success": True,
            "rejected_idea_index": idea_index,
        }

    def reject_all(self, reason: str = "") -> dict[str, Any]:
        pending = self.load_pending_review()
        if not pending:
            return {
                "success": False,
                "error": "No pending review found.",
            }

        ideas = pending.get("ideas", [])
        rejected_items = self.load_rejected_items()

        for index, idea in enumerate(ideas, 1):
            rejected_items.append(
                {
                    "rejected_at": datetime.utcnow().isoformat(),
                    "run_id": pending.get("run_id"),
                    "idea_index": index,
                    "reason": reason,
                    "idea": idea,
                }
            )

        pending["status"] = "rejected"
        pending["updated_at"] = datetime.utcnow().isoformat()
        self._write_json(self.pending_review_path, pending)
        self._write_json(self.rejected_items_path, rejected_items)

        return {
            "success": True,
            "rejected_count": len(ideas),
        }

    def load_pending_review(self) -> dict[str, Any] | None:
        return self._read_json(self.pending_review_path)

    def load_approved_idea(self) -> dict[str, Any] | None:
        return self._read_json(self.approved_idea_path)

    def load_rejected_items(self) -> list[dict[str, Any]]:
        data = self._read_json(self.rejected_items_path)
        if isinstance(data, list):
            return data
        return []

    def _build_result(
        self,
        *,
        decision: ReviewDecision,
        required_action: RequiredAction,
        reason: str,
        stage: str,
        run_id: str | None,
        idea: dict[str, Any],
        context: dict[str, Any],
        allowed_actions: list[str] | None = None,
    ) -> HumanReviewResult:
        allowed_actions = allowed_actions or [
            "approve_idea",
            "reject_idea",
            "more_ideas",
            "change_angle",
        ]

        telegram_message = self._build_telegram_message(
            decision=decision,
            required_action=required_action,
            reason=reason,
            stage=stage,
            idea=idea,
            allowed_actions=allowed_actions,
        )

        return HumanReviewResult(
            decision=decision,
            required_action=required_action,
            reason=reason,
            stage=stage,
            run_id=run_id,
            telegram_message=telegram_message,
            allowed_actions=allowed_actions,
            metadata={
                "idea": idea,
                "context": context,
                "created_at": datetime.utcnow().isoformat(),
            },
        )

    def _build_telegram_message(
        self,
        *,
        decision: ReviewDecision,
        required_action: RequiredAction,
        reason: str,
        stage: str,
        idea: dict[str, Any],
        allowed_actions: list[str],
    ) -> str:
        title = idea.get("idea_title") or idea.get("title") or "Untitled idea"
        reach_score = idea.get("reach_score", "N/A")
        confidence_score = idea.get("confidence_score", "N/A")
        risk_level = self._extract_risk_level(idea)

        lines = [
            "🧠 Human Review Gate",
            f"Stage: {stage}",
            f"Decision: {decision}",
            f"Required Action: {required_action}",
            f"Reason: {reason}",
            "",
            f"Idea: {title}",
            f"Reach Score: {reach_score}",
            f"Confidence Score: {confidence_score}",
            f"Risk Level: {risk_level}",
            "",
            "Allowed Actions:",
        ]

        for action in allowed_actions:
            lines.append(f"- {action}")

        return "\n".join(lines)

    def _extract_number(
        self,
        data: dict[str, Any],
        *,
        keys: list[str],
        default: float,
    ) -> float:
        for key in keys:
            value = data.get(key)
            if isinstance(value, (int, float)):
                return float(value)
            if isinstance(value, str):
                try:
                    return float(value)
                except ValueError:
                    continue
        return default

    def _extract_risk_level(self, idea: dict[str, Any]) -> str:
        direct = idea.get("risk_level") or idea.get("safety_level")
        if isinstance(direct, str):
            return direct.lower().strip()

        platform_risk = idea.get("platform_risk")
        if isinstance(platform_risk, dict):
            values = [str(v).lower().strip() for v in platform_risk.values()]
            if "critical" in values:
                return "critical"
            if "high" in values:
                return "high"
            if "medium" in values:
                return "medium"
            if values:
                return "low"

        safety_risks = idea.get("safety_risks")
        if isinstance(safety_risks, str) and safety_risks.strip():
            return "medium"

        return "low"

    def _write_json(self, path: Path, payload: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )

    def _read_json(self, path: Path) -> Any:
        if not path.exists():
            return None

        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None