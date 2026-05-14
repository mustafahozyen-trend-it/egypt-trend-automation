"""Cost Guard - prevents unwanted API spending."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


DecisionType = Literal["allow", "block", "require_approval"]


@dataclass
class CostDecision:
    decision: DecisionType
    reason: str
    estimated_cost: float


class CostGuard:
    def __init__(self) -> None:
        # تقدر تغير القيم دي لاحقًا
        self.max_auto_cost = 0.05  # أي حاجة أقل من 5 سنت تتنفذ تلقائي
        self.max_total_budget = 5.0  # ميزانية يومية مبدئية
        self.current_spent = 0.0

    def check(
        self,
        action: str,
        estimated_cost: float,
        mode: str = "cheap",
    ) -> CostDecision:

        # 🚫 لو الوضع cheap امنع أي حاجة غالية
        if mode == "cheap" and estimated_cost > 0:
            return CostDecision(
                decision="block",
                reason=f"Blocked in cheap mode: {action}",
                estimated_cost=estimated_cost,
            )

        # 🟡 لو التكلفة أعلى من الحد التلقائي → اطلب موافقة
        if estimated_cost > self.max_auto_cost:
            return CostDecision(
                decision="require_approval",
                reason=f"Cost {estimated_cost}$ requires approval",
                estimated_cost=estimated_cost,
            )

        # 🔴 لو تعدينا الميزانية
        if self.current_spent + estimated_cost > self.max_total_budget:
            return CostDecision(
                decision="block",
                reason="Budget exceeded",
                estimated_cost=estimated_cost,
            )

        # ✅ السماح
        self.current_spent += estimated_cost

        return CostDecision(
            decision="allow",
            reason="Allowed within budget",
            estimated_cost=estimated_cost,
        )