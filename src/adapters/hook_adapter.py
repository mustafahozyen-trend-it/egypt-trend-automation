from __future__ import annotations
from typing import Any
from src.modules.hook_multiplier_engine import HookMultiplierEngine

class HookEngineAdapter:
    def __init__(self):
        self.engine = HookMultiplierEngine()

    def generate(self, idea: dict[str, Any], fusion: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.engine.generate(idea, fusion)
