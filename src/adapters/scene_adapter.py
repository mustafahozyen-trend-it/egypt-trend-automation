from __future__ import annotations
from typing import Any
from src.modules.scene_blueprint_engine import SceneBlueprintEngine

class SceneBuilderAdapter:
    def __init__(self):
        self.engine = SceneBlueprintEngine()

    def build(self, idea: dict[str, Any], hook_result: dict[str, Any], fusion: dict[str, Any] | None = None) -> dict[str, Any]:
        # SceneBlueprintEngine.build تتوقع (idea, fusion, hook_result)
        return self.engine.build(idea=idea, fusion=fusion, hook_result=hook_result)
