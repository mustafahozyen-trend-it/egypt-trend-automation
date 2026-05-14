from __future__ import annotations

import base64
import os
from pathlib import Path
from typing import Optional

import aiohttp

from src.modules.artifact_store import ArtifactStore
from src.modules.config_manager import get_config
from src.modules.logger import get_logger
from src.utils.models import ContentPackage, GeneratedAsset

logger = get_logger("image_generator")


class ImageGenerator:
    OPENAI_URL = "https://api.openai.com/v1/images/generations"

    def __init__(self, artifact_store: ArtifactStore) -> None:
        self.config = get_config()
        self.artifact_store = artifact_store
        self.api_key = (
            os.getenv("OPENAI_API_KEY", "")
            or self.config.get("openai.api_key", "")
        )

    async def generate(
        self, content: ContentPackage, run_id: str
    ) -> GeneratedAsset:

        logger.info(f"Generating image with OpenAI for: {content.trend_title}")

        prompt = content.image_prompt or self._fallback_prompt()

        try:
            image_bytes = await self._call_openai(prompt)

            if not image_bytes:
                raise Exception("No image returned")

            # save image
            path = self.artifact_store.save_file(
                run_id, "final.png", image_bytes, sub_dir="image"
            )

            self.artifact_store.copy_to_latest(path, "image")

            return GeneratedAsset(
                asset_type="image",
                file_path=str(path),
                prompt_used=prompt,
                generation_params={"provider": "openai"},
                attempts=1,
                success=True,
                error_message=None,
                metadata={}
            )

        except Exception as e:
            logger.error(f"Image generation failed: {e}")

            return GeneratedAsset(
                asset_type="image",
                file_path="",
                prompt_used=prompt,
                generation_params={},
                attempts=1,
                success=False,
                error_message=str(e),
                metadata={}
            )

    async def _call_openai(self, prompt: str) -> Optional[bytes]:

        if not self.api_key:
            raise Exception("OPENAI_API_KEY missing")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": "gpt-image-1",
            "prompt": prompt,
            "size": "1024x1024"
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(self.OPENAI_URL, headers=headers, json=payload) as resp:

                if resp.status != 200:
                    text = await resp.text()
                    raise Exception(f"OpenAI error {resp.status}: {text}")

                data = await resp.json()

                b64 = data["data"][0]["b64_json"]
                return base64.b64decode(b64)

    def _fallback_prompt(self) -> str:
        return "colorful cartoon style illustration, bright, kid friendly, no text, no real people"