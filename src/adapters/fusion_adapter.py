from __future__ import annotations
from typing import Any
from src.modules.fusion_engine import FusionEngine

class FusionUpgradeAdapter:
    def __init__(self):
        self.engine = FusionEngine()

    def upgrade(self, fusion: dict[str, Any], hook_result: dict[str, Any], scene_plan: dict[str, Any]) -> dict[str, Any]:
        # نعيد بناء idea من البيانات المتاحة
        idea = {
            "idea_title": fusion.get("idea_title", ""),
            "visual_core": fusion.get("visual_hook", ""),
            "primary_trigger": hook_result.get("trigger", "curiosity"),
            "one_image_scene": fusion.get("visual_hook", ""),
            "retention_reason": hook_result.get("best_hook", {}).get("text", ""),
            "loop_logic": fusion.get("loop_design", ""),
            "cinematic_30s": scene_plan.get("scene_sequence", [{}])[0].get("scene", "") if scene_plan else "",
        }
        analysis = self.engine.analyze(idea)
        return {
            "decision": analysis["decision"],
            "upgraded_fusion_score": analysis["fusion_score"],
            "weak_points": analysis["weak_points"],
            "fixes": analysis.get("fixes", []),
            "visual_score": analysis["visual_score"],
            "retention_score": analysis["retention_score"],
        }
