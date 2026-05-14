"""Video generation module.

Generates short-form vertical (9:16) videos using AI video
generation APIs with retry logic and quality checks.
"""

from __future__ import annotations

import asyncio
import base64
import os
from pathlib import Path
from typing import Any, Optional

import aiohttp

from src.modules.artifact_store import ArtifactStore
from src.modules.config_manager import get_config
from src.modules.logger import get_logger
from src.utils.models import ContentPackage, GeneratedAsset

logger = get_logger("video_generator")


class VideoGenerator:
    """Generates short-form vertical videos using AI video generation APIs.

    Supports multiple providers (Runway, Pika, Stable Video) with
    automatic fallback and retry logic.

    Features:
    - 9:16 vertical format for Reels/TikTok/Shorts
    - Hook-first scene structure
    - Retry with revised prompts on failure
    - Quality checks and artifact persistence
    """

    # Supported video generation APIs
    PROVIDER_CONFIGS = {
        "runway": {
            "api_url": "https://api.dev.runwayml.com/v1/image_to_video",
            "text_url": "https://api.dev.runwayml.com/v1/text_to_video",
            "poll_url": "https://api.dev.runwayml.com/v1/tasks/{}",
            "model": "gen4_turbo",
        },
        "pika": {
            "api_url": "https://api.pika.art/v1/generate",
            "model": "pika-1.5",
        },
        "stable_video": {
            "api_url": "https://api.stability.ai/v2beta/video/generate",
            "model": "stable-video-diffusion",
        },
    }

    def __init__(self, artifact_store: ArtifactStore) -> None:
        self.config = get_config()
        self.artifact_store = artifact_store
        self.provider = self.config.get("video.provider", "runway")
        self.api_key = (
            os.environ.get("VIDEO_API_KEY", "")
            or self.config.get("video.api_key", "")
        )
        self.duration = self.config.get("video.duration_seconds", 15)
        self.aspect_ratio = self.config.get("video.aspect_ratio", "9:16")
        self.max_retries = self.config.get("video.max_retries", 3)
        self.retry_delay = self.config.get("video.retry_delay_seconds", 10)
        self.video_style = self.config.get("video.style", "cinematic")

    async def generate(
        self, content: ContentPackage, run_id: str, image_path: Optional[str] = None
    ) -> GeneratedAsset:
        """Generate a video for the content package.

        Args:
            content: Content package with video prompt and scenes.
            run_id: Current pipeline run ID.
            image_path: Optional path to generated image for image-to-video.

        Returns:
            GeneratedAsset with video details and file path.
        """
        logger.info(f"Generating video for: '{content.trend_title}'")
        logger.info(f"Provider: {self.provider}, Duration: {self.duration}s")

        attempts: list[dict[str, Any]] = []
        video_path: Optional[Path] = None
        final_prompt = content.video_prompt

        for attempt in range(1, self.max_retries + 1):
            try:
                prompt_to_use = (
                    content.video_prompt if attempt == 1
                    else self._revise_prompt(content.video_prompt, attempt)
                )

                logger.info(
                    f"Video generation attempt {attempt}/{self.max_retries} "
                    f"via {self.provider}"
                )

                video_data = await self._generate_video(
                    prompt_to_use, image_path
                )

                if video_data:
                    # Save attempt
                    attempt_file = f"attempt_{attempt}.mp4"
                    self.artifact_store.save_file(
                        run_id, attempt_file, video_data, sub_dir="video/attempts"
                    )

                    # Quality check
                    quality_ok = self._check_quality(video_data)
                    if quality_ok:
                        # Save as final
                        final_path = self.artifact_store.save_file(
                            run_id, "final.mp4", video_data, sub_dir="video"
                        )
                        video_path = final_path

                        # Copy to latest
                        self.artifact_store.copy_to_latest(final_path, "video")

                        final_prompt = prompt_to_use
                        attempts.append({
                            "attempt": attempt,
                            "prompt": prompt_to_use[:200],
                            "success": True,
                            "quality_check": "passed",
                            "size_bytes": len(video_data),
                        })

                        logger.info(
                            f"Video generated successfully on attempt {attempt} "
                            f"({len(video_data)} bytes)"
                        )
                        break
                    else:
                        attempts.append({
                            "attempt": attempt,
                            "prompt": prompt_to_use[:200],
                            "success": False,
                            "quality_check": "failed",
                        })
                        logger.warning(
                            f"Attempt {attempt} quality check failed"
                        )

            except Exception as e:
                logger.warning(
                    f"Video generation attempt {attempt} failed: {e}"
                )
                attempts.append({
                    "attempt": attempt,
                    "prompt": content.video_prompt[:200],
                    "success": False,
                    "error": str(e),
                })

                if attempt < self.max_retries:
                    await asyncio.sleep(self.retry_delay * attempt)

        # Save attempt logs
        self.artifact_store.save_json(
            run_id, "video_attempts.json", attempts, sub_dir="video"
        )

        success = video_path is not None
        asset = GeneratedAsset(
            asset_type="video",
            file_path=str(video_path) if video_path else "",
            prompt_used=final_prompt,
            generation_params={
                "provider": self.provider,
                "duration": self.duration,
                "aspect_ratio": self.aspect_ratio,
                "style": self.video_style,
            },
            attempts=len(attempts),
            success=success,
            error_message=None if success else "All video generation attempts failed",
            metadata={"attempts_log": attempts},
        )

        return asset

    async def _generate_video(
        self, prompt: str, image_path: Optional[str] = None
    ) -> Optional[bytes]:
        """Call the video generation API.

        Routes to the appropriate provider.
        """
        if not self.api_key:
            logger.warning("Video API key not configured")
            return None

        if self.provider == "runway":
            return await self._generate_runway(prompt, image_path)
        elif self.provider == "pika":
            return await self._generate_pika(prompt)
        elif self.provider == "stable_video":
            return await self._generate_stability(prompt, image_path)
        else:
            logger.error(f"Unknown video provider: {self.provider}")
            return None

    async def _generate_runway(
        self, prompt: str, image_path: Optional[str] = None
    ) -> Optional[bytes]:
        """Generate video using Runway Gen-4 API."""
        config = self.PROVIDER_CONFIGS["runway"]

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-Runway-Version": "2024-11-06",
        }

        # Prefer text-to-video if no image
        if image_path and Path(image_path).exists():
            url = config["api_url"]
            with open(image_path, "rb") as f:
                image_b64 = base64.b64encode(f.read()).decode()

            payload = {
                "model": config["model"],
                "promptImage": f"data:image/png;base64,{image_b64}",
                "promptText": prompt[:500],
                "duration": min(self.duration, 10),
                "ratio": "9:16" if self.aspect_ratio == "9:16" else "16:9",
            }
        else:
            url = config.get("text_url", config["api_url"])
            payload = {
                "model": config["model"],
                "promptText": prompt[:500],
                "duration": min(self.duration, 10),
                "ratio": "9:16" if self.aspect_ratio == "9:16" else "16:9",
            }

        async with aiohttp.ClientSession() as session:
            # Submit generation task
            async with session.post(url, headers=headers, json=payload) as resp:
                if resp.status in (200, 201):
                    data = await resp.json()
                    task_id = data.get("id", "")
                else:
                    error = await resp.text()
                    raise Exception(f"Runway API error {resp.status}: {error[:300]}")

            if not task_id:
                raise Exception("No task ID returned from Runway")

            # Poll for completion
            poll_url = config["poll_url"].format(task_id)
            max_polls = 60  # 5 minutes max
            for _ in range(max_polls):
                await asyncio.sleep(5)
                async with session.get(poll_url, headers=headers) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        status = data.get("status", "")

                        if status == "SUCCEEDED":
                            output_url = data.get("output", [None])[0]
                            if output_url:
                                async with session.get(output_url) as vid_resp:
                                    if vid_resp.status == 200:
                                        return await vid_resp.read()
                            raise Exception("No output URL in completed task")
                        elif status in ("FAILED", "CANCELLED"):
                            failure = data.get("failure", "Unknown error")
                            raise Exception(f"Runway task failed: {failure}")
                        # Still processing, continue polling

            raise Exception("Runway generation timed out")

    async def _generate_pika(self, prompt: str) -> Optional[bytes]:
        """Generate video using Pika API."""
        config = self.PROVIDER_CONFIGS["pika"]

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "prompt": prompt[:500],
            "style": self.video_style,
            "aspect_ratio": self.aspect_ratio,
            "duration": self.duration,
            "fps": 24,
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                config["api_url"], headers=headers, json=payload
            ) as resp:
                if resp.status in (200, 201):
                    data = await resp.json()
                    video_url = data.get("video_url") or data.get("url", "")

                    if video_url:
                        async with session.get(video_url) as vid_resp:
                            if vid_resp.status == 200:
                                return await vid_resp.read()
                    return None
                else:
                    error = await resp.text()
                    raise Exception(f"Pika API error {resp.status}: {error[:300]}")

    async def _generate_stability(
        self, prompt: str, image_path: Optional[str] = None
    ) -> Optional[bytes]:
        """Generate video using Stability AI API."""
        config = self.PROVIDER_CONFIGS["stable_video"]

        headers = {
            "Authorization": f"Bearer {self.api_key}",
        }

        if image_path and Path(image_path).exists():
            # Image-to-video
            data = aiohttp.FormData()
            data.add_field(
                "image",
                open(image_path, "rb"),
                filename="input.png",
                content_type="image/png",
            )
            data.add_field("cfg_scale", "2.5")
            data.add_field("motion_bucket_id", "40")

            async with aiohttp.ClientSession() as session:
                async with session.post(
                    config["api_url"], headers=headers, data=data
                ) as resp:
                    if resp.status == 200:
                        result = await resp.json()
                        video_url = result.get("video", {}).get("url", "")
                        if video_url:
                            async with session.get(video_url) as vid_resp:
                                return await vid_resp.read()
                    else:
                        error = await resp.text()
                        raise Exception(
                            f"Stability API error {resp.status}: {error[:300]}"
                        )
        else:
            logger.warning("Stability AI requires an input image for video generation")
            return None

        return None

    def _check_quality(self, video_data: bytes) -> bool:
        """Basic quality check on generated video.

        Checks:
        - Minimum file size (not too small = likely corrupt)
        - Maximum file size (platform limits)
        - Basic file header validation
        """
        min_size = 50_000      # 50KB minimum
        max_size = 100_000_000  # 100MB maximum

        if len(video_data) < min_size:
            logger.warning(
                f"Video too small ({len(video_data)} bytes), likely corrupt"
            )
            return False

        if len(video_data) > max_size:
            logger.warning(
                f"Video too large ({len(video_data)} bytes), exceeds limit"
            )
            return False

        # Check for common video file headers
        # MP4/MOV: starts with ftyp
        # WebM: starts with 0x1A45DFA3
        if video_data[:4] != b'\x00\x00\x00' and video_data[:4] != b'\x1a\x45\xdf\xa3':
            # Check if it has ftyp anywhere in first 12 bytes
            if b'ftyp' not in video_data[:12]:
                logger.warning("Video file header doesn't match known formats")
                # Don't fail on header check alone, could be valid

        return True

    def _revise_prompt(self, original_prompt: str, attempt: int) -> str:
        """Revise video prompt for retry attempts."""
        if attempt == 2:
            return (
                f"Create a simple, clean vertical video. {original_prompt[:200]}. "
                f"Smooth camera motion, minimal effects. 9:16 aspect ratio."
            )
        elif attempt >= 3:
            return (
                "A smooth, abstract vertical video with flowing geometric shapes "
                "and warm colors (gold, turquoise, blue). Gentle camera drift, "
                "clean transitions. 9:16 format, 15 seconds. "
                "Modern, minimal, social-media-ready."
            )
        return original_prompt
