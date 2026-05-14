from __future__ import annotations


class PlatformProfiles:

    def get(self):

        return {
            "tiktok": {
                "max_duration": 30,
                "preferred_hooks": ["curiosity", "surprise", "loop"],
                "risk_level": "medium",
                "style": "fast, visual, exaggerated",
            },
            "instagram_reels": {
                "max_duration": 30,
                "preferred_hooks": ["visual", "aesthetic", "clean"],
                "risk_level": "low",
                "style": "clean, aesthetic, loopable",
            },
            "youtube_shorts": {
                "max_duration": 60,
                "preferred_hooks": ["curiosity", "story"],
                "risk_level": "low",
                "style": "story-driven, retention-focused",
            },
        }