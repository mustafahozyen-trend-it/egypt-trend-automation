"""Cost guard module."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CostDecision:
    allowed: bool
    requires_confirmation: bool
    reason: str
    estimated_level: str


class CostGuard:
    def __init__(
        self,
        mode: str = "cheap",
        paid_calls_allowed: bool = False,
        daily_budget_level: str = "low",
    ) -> None:
        self.mode = mode
        self.paid_calls_allowed = paid_calls_allowed
        self.daily_budget_level = daily_budget_level

    def check(self, action: str) -> CostDecision:
        paid_actions = {
            "generate_video",
            "regenerate_video",
            "premium_image",
            "publish_paid",
        }

        if action in paid_actions and not self.paid_calls_allowed:
            return CostDecision(
                allowed=False,
                requires_confirmation=True,
                reason=f"Action '{action}' may require paid API usage.",
                estimated_level="medium",
            )

        if self.mode == "cheap" and action in {"generate_video", "regenerate_video"}:
            return CostDecision(
                allowed=False,
                requires_confirmation=True,
                reason="Cheap mode blocks paid video generation until approval.",
                estimated_level="medium",
            )

        return CostDecision(
            allowed=True,
            requires_confirmation=False,
            reason="Allowed under current cost settings.",
            estimated_level="low",
        )