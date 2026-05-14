from __future__ import annotations

from typing import Any
from src.modules.platform_profiles import PlatformProfiles


class PlatformSelector:

    def __init__(self):
        self.profiles = PlatformProfiles().get()

    def select(self, fusion: dict[str, Any]):

        best_platform = None
        best_score = 0

        for name, profile in self.profiles.items():

            score = 0

            if fusion.get("retention_score", 0) > 7:
                score += 2

            if fusion.get("visual_score", 0) > 7:
                score += 2

            if fusion.get("over_exaggeration_score", 0) > 7:
                if name == "tiktok":
                    score += 3

            if name == "instagram_reels":
                score += 1

            if score > best_score:
                best_score = score
                best_platform = name

        return {
            "best_platform": best_platform,
            "score": best_score,
        }