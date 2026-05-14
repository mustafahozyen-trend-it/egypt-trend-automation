from __future__ import annotations
from typing import Any
from src.modules.logger import get_logger

logger = get_logger("fallback_engine")


class FallbackEngine:

    def reach(self, signal: str):

        return {
            "idea_title": f"فكرة آمنة من {signal[:30]}",
            "primary_trigger": "curiosity",
            "visual_core": "عنصر واحد واضح",
            "reach_score": 7,
            "decision": "build",
        }

    def hook(self, idea: dict):

        return {
            "best_hook": {
                "type": "curiosity",
                "text": "استنى وشوف",
                "score": 7
            },
            "decision": "approve"
        }

    def scene(self, idea: dict):

        return {
            "hook_text": "استنى وشوف",
            "loop": True,
            "decision": "approve"
        }

    def image(self):

        return {
            "prompt": "cartoon safe exaggerated visual",
            "decision": "approve"
        }