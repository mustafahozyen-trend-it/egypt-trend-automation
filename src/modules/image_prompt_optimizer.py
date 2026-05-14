from __future__ import annotations

from typing import Any

from src.modules.logger import get_logger

logger = get_logger("image_prompt_optimizer")


class ImagePromptOptimizer:
    def optimize(
        self,
        idea: dict[str, Any],
        scene_blueprint: dict[str, Any],
    ) -> dict[str, Any]:
        first_frame = str(scene_blueprint.get("first_frame", "")).strip()
        mood = str(scene_blueprint.get("mood", "curious playful")).strip()
        title = str(scene_blueprint.get("title", idea.get("idea_title", ""))).strip()

        base_scene = first_frame or idea.get("one_image_scene") or idea.get("visual_core") or title

        optimized_prompt = (
            f"Vertical 9:16 cinematic social media image. "
            f"Main scene: {base_scene}. "
            f"Mood: {mood}. "
            f"One clear subject, strong center composition, high visual contrast, "
            f"implied motion, dramatic but family-friendly lighting, clean background, "
            f"modern animated/cartoon-safe style, high detail, sharp focus, "
            f"designed as the first frame of a viral short-form video. "
            f"No real people, no logos, no brands, no copyrighted characters, "
            f"no dangerous actions, no politics, no religious symbols."
        )

        negative_prompt = (
            "real people, celebrities, logos, brands, copyrighted characters, "
            "politics, religious controversy, violence, danger, cluttered composition, "
            "blurry, low quality, text artifacts, watermark"
        )

        result = {
            "optimized_image_prompt": optimized_prompt,
            "negative_prompt": negative_prompt,
            "style_notes": "vertical, cinematic, clean, one-subject, high-contrast, safe",
            "decision": "approve",
        }

        logger.info("Image prompt optimized")
        return result