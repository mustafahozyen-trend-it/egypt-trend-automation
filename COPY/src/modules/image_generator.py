"""Image generation module using Gemini API.

Generates images from prompts with retry logic, fallback prompts,
and artifact persistence.
"""

from __future__ import annotations

import base64
import os
from pathlib import Path
from typing import Any, Optional

import aiohttp

from src.modules.artifact_store import ArtifactStore
from src.modules.config_manager import get_config
from src.modules.logger import get_logger
from src.utils.models import ContentPackage, GeneratedAsset
from src.utils.retry import retry_with_fallback

logger = get_logger("image_generator")


class ImageGenerator:
    """Generates images using Gemini/Imagen API.

    Features:
    - Prompt creation and refinement
    - Retries with revised/simplified prompts on failure
    - Metadata capture and artifact persistence
    - Fallback to safer generic interpretation
    """

    GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"

    def __init__(self, artifact_store: ArtifactStore) -> None:
        self.config = get_config()
        self.artifact_store = artifact_store
        self.api_key = (
            os.environ.get("GEMINI_API_KEY", "")
            or self.config.get("gemini.api_key", "")
        )
        self.image_model = self.config.get(
            "gemini.image_model", "imagen-3.0-generate-002"
        )
        self.max_retries = self.config.get("gemini.max_retries", 3)
        self.retry_delay = self.config.get("gemini.retry_delay_seconds", 5)

    async def generate(
        self, content: ContentPackage, run_id: str
    ) -> GeneratedAsset:
        """Generate an image for the content package.

        Tries the primary prompt first, then simplifies on failure.

        Args:
            content: Content package with image prompt.
            run_id: Current pipeline run ID.

        Returns:
            GeneratedAsset with image details and file path.
        """
        logger.info(f"Generating image for: '{content.trend_title}'")

        primary_prompt = content.image_prompt
        fallback_prompt = self._build_safe_fallback_prompt(content)

        attempts: list[dict[str, Any]] = []
        image_path: Optional[Path] = None
        final_prompt = primary_prompt

        # Try primary prompt with retries
        for attempt in range(1, self.max_retries + 1):
            try:
                prompt_to_use = (
                    primary_prompt if attempt <= 2
                    else self._simplify_prompt(primary_prompt, attempt)
                )

                logger.info(
                    f"Image generation attempt {attempt}/{self.max_retries}"
                )

                image_data = await self._call_imagen_api(prompt_to_use)

                if image_data:
                    # Save the image
                    filename = f"generated_{attempt}.png"
                    image_path = self.artifact_store.save_file(
                        run_id, filename, image_data, sub_dir="image"
                    )

                    # Also save as final
                    final_path = self.artifact_store.save_file(
                        run_id, "final.png", image_data, sub_dir="image"
                    )

                    # Copy to latest
                    self.artifact_store.copy_to_latest(final_path, "image")

                    final_prompt = prompt_to_use
                    attempts.append({
                        "attempt": attempt,
                        "prompt": prompt_to_use,
                        "success": True,
                    })

                    logger.info(f"Image generated successfully on attempt {attempt}")
                    break

            except Exception as e:
                logger.warning(
                    f"Image generation attempt {attempt} failed: {e}"
                )
                attempts.append({
                    "attempt": attempt,
                    "prompt": prompt_to_use if 'prompt_to_use' in locals() else primary_prompt,
                    "success": False,
                    "error": str(e),
                })

                if attempt < self.max_retries:
                    import asyncio
                    await asyncio.sleep(self.retry_delay * attempt)

        # If all retries failed, try fallback
        if not image_path:
            logger.warning("Primary prompts exhausted. Trying fallback prompt...")
            try:
                image_data = await self._call_imagen_api(fallback_prompt)
                if image_data:
                    image_path = self.artifact_store.save_file(
                        run_id, "final.png", image_data, sub_dir="image"
                    )
                    self.artifact_store.copy_to_latest(image_path, "image")
                    final_prompt = fallback_prompt
                    attempts.append({
                        "attempt": "fallback",
                        "prompt": fallback_prompt,
                        "success": True,
                    })
                    logger.info("Fallback image generated successfully")
            except Exception as e:
                logger.error(f"Fallback image generation also failed: {e}")
                attempts.append({
                    "attempt": "fallback",
                    "prompt": fallback_prompt,
                    "success": False,
                    "error": str(e),
                })

        # Save attempt logs
        self.artifact_store.save_json(
            run_id, "image_attempts.json", attempts, sub_dir="image"
        )

        success = image_path is not None
        asset = GeneratedAsset(
            asset_type="image",
            file_path=str(image_path) if image_path else "",
            prompt_used=final_prompt,
            generation_params={
                "model": self.image_model,
                "style": content.image_style_notes,
            },
            attempts=len(attempts),
            success=success,
            error_message=None if success else "All generation attempts failed",
            metadata={"attempts_log": attempts},
        )

        return asset

    async def _call_imagen_api(self, prompt: str) -> Optional[bytes]:
        """Call the Gemini Imagen API to generate an image.

        Args:
            prompt: Image generation prompt.

        Returns:
            Image bytes, or None if generation failed.
        """
        if not self.api_key:
            logger.warning("Gemini API key not configured for image generation")
            return None

        url = f"{self.GEMINI_API_BASE}/models/{self.image_model}:generateImages"
        params = {"key": self.api_key}

        payload = {
            "instances": [{"prompt": prompt}],
            "parameters": {
                "sampleCount": 1,
                "aspectRatio": "1:1",
                "safetyFilterLevel": "block_medium_and_above",
                "personGeneration": "dont_allow",
            },
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(url, params=params, json=payload) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    predictions = data.get("predictions", [])
                    if predictions:
                        b64_image = predictions[0].get(
                            "bytesBase64Encoded", ""
                        )
                        if b64_image:
                            return base64.b64decode(b64_image)

                    # Try alternative response format (Gemini 2.0)
                    candidates = data.get("candidates", [])
                    if candidates:
                        parts = (
                            candidates[0].get("content", {}).get("parts", [])
                        )
                        for part in parts:
                            if "inlineData" in part:
                                b64 = part["inlineData"].get("data", "")
                                if b64:
                                    return base64.b64decode(b64)

                    logger.warning("API returned 200 but no image data found")
                    return None
                elif resp.status == 400:
                    error_text = await resp.text()
                    logger.warning(
                        f"Image API rejected prompt (400): {error_text[:300]}"
                    )
                    raise ValueError(f"Prompt rejected: {error_text[:200]}")
                else:
                    error_text = await resp.text()
                    raise Exception(
                        f"Image API error {resp.status}: {error_text[:300]}"
                    )

    def _simplify_prompt(self, prompt: str, attempt: int) -> str:
        """Simplify a prompt for retry attempts.

        Each retry simplifies further to avoid content policy issues.
        """
        if attempt == 2:
            return (
                f"Abstract artistic interpretation of the concept: "
                f"{prompt[:150]}. No people, no text, no logos. "
                f"Vibrant colors, modern design, social media style."
            )
        elif attempt >= 3:
            return (
                "A vibrant abstract geometric design with Egyptian-inspired "
                "patterns. Gold, turquoise, and deep blue color palette. "
                "Modern, clean, social-media-optimized. No people, no text."
            )
        return prompt

    def _build_safe_fallback_prompt(self, content: ContentPackage) -> str:
        """Build a maximally safe fallback prompt."""
        return (
            "A beautiful abstract digital art piece with warm Egyptian-inspired "
            "colors: golden amber, turquoise blue, and rich purple. Geometric "
            "patterns flowing dynamically across the frame. Glowing neon accents. "
            "Modern minimalist social media aesthetic. No people, no faces, "
            "no text, no logos. 1080x1080."
        )
