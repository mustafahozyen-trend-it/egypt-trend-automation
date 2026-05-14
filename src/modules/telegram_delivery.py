"""Telegram delivery module.

Sends generated content (image, video, structured report) to
a Telegram channel/chat via the Bot API.
"""

from __future__ import annotations

import asyncio
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import aiohttp

from src.modules.config_manager import get_config
from src.modules.logger import get_logger
from src.utils.models import (
    ContentPackage,
    DeliveryResult,
    GeneratedAsset,
    PipelineRun,
    PlatformName,
    ScoredTrend,
)
from src.utils.retry import retry_async

logger = get_logger("telegram_delivery")


class TelegramDelivery:
    """Sends content to Telegram via the Bot API.

    Features:
    - Send image, video, and text reports
    - Handle large files (chunked upload)
    - Retry on failure
    - Support approval_mode (interactive approval via Telegram)
    - Rich HTML/Markdown formatted messages
    """

    API_BASE = "https://api.telegram.org/bot{token}"
    MAX_MESSAGE_LENGTH = 4096
    MAX_CAPTION_LENGTH = 1024
    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB for bots

    def __init__(self) -> None:
        self.config = get_config()
        self.bot_token = (
            os.environ.get("TELEGRAM_BOT_TOKEN", "")
            or self.config.get("telegram.bot_token", "")
        )
        self.chat_id = (
            os.environ.get("TELEGRAM_CHAT_ID", "")
            or self.config.get("telegram.chat_id", "")
        )

    @property
    def api_url(self) -> str:
        return self.API_BASE.format(token=self.bot_token)

    @retry_async(max_attempts=3, base_delay=5.0)
    async def send_report(
        self,
        run: PipelineRun,
        selected: Optional[ScoredTrend],
        top_10: list[ScoredTrend],
        content: Optional[ContentPackage],
    ) -> DeliveryResult:
        """Send the structured trend report to Telegram.

        Args:
            run: Current pipeline run data.
            selected: Selected trend (or None).
            top_10: Top 10 scored trends.
            content: Generated content package (or None).

        Returns:
            DeliveryResult with delivery status.
        """
        logger.info("Sending trend report to Telegram...")

        report = self._format_report(run, selected, top_10, content)

        # Split if too long
        messages = self._split_message(report)

        message_ids = []
        for i, msg in enumerate(messages):
            result = await self._send_message(msg, parse_mode="HTML")
            if result:
                message_ids.append(str(result.get("message_id", "")))

        return DeliveryResult(
            platform=PlatformName.TELEGRAM,
            success=len(message_ids) > 0,
            message_id=",".join(message_ids),
            metadata={"parts_sent": len(message_ids)},
        )

    @retry_async(max_attempts=3, base_delay=5.0)
    async def send_image(
        self, image_asset: GeneratedAsset, caption: str = ""
    ) -> DeliveryResult:
        """Send a generated image to Telegram.

        Args:
            image_asset: Generated image asset.
            caption: Optional caption for the image.

        Returns:
            DeliveryResult with delivery status.
        """
        logger.info("Sending image to Telegram...")

        if not image_asset.success or not image_asset.file_path:
            return DeliveryResult(
                platform=PlatformName.TELEGRAM,
                success=False,
                error_message="No image to send (generation failed)",
            )

        file_path = Path(image_asset.file_path)
        if not file_path.exists():
            return DeliveryResult(
                platform=PlatformName.TELEGRAM,
                success=False,
                error_message=f"Image file not found: {file_path}",
            )

        # Truncate caption if needed
        if len(caption) > self.MAX_CAPTION_LENGTH:
            caption = caption[: self.MAX_CAPTION_LENGTH - 3] + "..."

        result = await self._send_photo(file_path, caption)
        return DeliveryResult(
            platform=PlatformName.TELEGRAM,
            success=result is not None,
            message_id=str(result.get("message_id", "")) if result else None,
        )

    @retry_async(max_attempts=3, base_delay=5.0)
    async def send_video(
        self, video_asset: GeneratedAsset, caption: str = ""
    ) -> DeliveryResult:
        """Send a generated video to Telegram.

        Args:
            video_asset: Generated video asset.
            caption: Optional caption for the video.

        Returns:
            DeliveryResult with delivery status.
        """
        logger.info("Sending video to Telegram...")

        if not video_asset.success or not video_asset.file_path:
            return DeliveryResult(
                platform=PlatformName.TELEGRAM,
                success=False,
                error_message="No video to send (generation failed)",
            )

        file_path = Path(video_asset.file_path)
        if not file_path.exists():
            return DeliveryResult(
                platform=PlatformName.TELEGRAM,
                success=False,
                error_message=f"Video file not found: {file_path}",
            )

        # Check file size
        file_size = file_path.stat().st_size
        if file_size > self.MAX_FILE_SIZE:
            logger.warning(
                f"Video too large for Telegram ({file_size} bytes). "
                f"Sending as document instead."
            )
            result = await self._send_document(file_path, caption)
        else:
            if len(caption) > self.MAX_CAPTION_LENGTH:
                caption = caption[: self.MAX_CAPTION_LENGTH - 3] + "..."
            result = await self._send_video_file(file_path, caption)

        return DeliveryResult(
            platform=PlatformName.TELEGRAM,
            success=result is not None,
            message_id=str(result.get("message_id", "")) if result else None,
        )

    async def send_approval_request(
        self, content: ContentPackage, run_id: str
    ) -> Optional[str]:
        """Send an approval request with inline keyboard.

        Args:
            content: Content package to approve.
            run_id: Current run ID.

        Returns:
            Message ID of the approval request, or None.
        """
        logger.info("Sending approval request to Telegram...")

        text = (
            f"<b>🔔 APPROVAL REQUIRED</b>\n\n"
            f"<b>Trend:</b> {content.trend_title}\n"
            f"<b>Angle:</b> {content.content_angle}\n"
            f"<b>Hook:</b> {content.hook}\n\n"
            f"<b>Run ID:</b> <code>{run_id}</code>\n\n"
            f"Reply with:\n"
            f"✅ <code>/approve {run_id}</code> to publish\n"
            f"❌ <code>/reject {run_id}</code> to skip"
        )

        result = await self._send_message(text, parse_mode="HTML")
        if result:
            return str(result.get("message_id", ""))
        return None

    async def check_approval(
        self, run_id: str, timeout_minutes: int = 120
    ) -> bool:
        """Poll for approval response via Telegram updates.

        Args:
            run_id: Run ID to check approval for.
            timeout_minutes: How long to wait for approval.

        Returns:
            True if approved, False if rejected or timed out.
        """
        logger.info(
            f"Waiting for approval (timeout: {timeout_minutes} min)..."
        )

        deadline = datetime.utcnow().timestamp() + (timeout_minutes * 60)
        last_update_id = 0

        while datetime.utcnow().timestamp() < deadline:
            try:
                updates = await self._get_updates(offset=last_update_id + 1)
                for update in updates:
                    last_update_id = update.get("update_id", last_update_id)
                    message = update.get("message", {})
                    text = message.get("text", "")

                    if f"/approve {run_id}" in text:
                        logger.info("Approval received!")
                        return True
                    elif f"/reject {run_id}" in text:
                        logger.info("Rejection received.")
                        return False
            except Exception as e:
                logger.warning(f"Error checking approval: {e}")

            await asyncio.sleep(10)  # Poll every 10 seconds

        logger.warning("Approval timed out")
        return False

    async def _send_message(
        self, text: str, parse_mode: str = "HTML"
    ) -> Optional[dict[str, Any]]:
        """Send a text message via Telegram Bot API."""
        if not self.bot_token or not self.chat_id:
            logger.warning("Telegram credentials not configured")
            return None

        url = f"{self.api_url}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True,
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data.get("result")
                else:
                    error = await resp.text()
                    logger.error(f"Telegram send failed ({resp.status}): {error[:300]}")
                    return None

    async def _send_photo(
        self, file_path: Path, caption: str = ""
    ) -> Optional[dict[str, Any]]:
        """Send a photo via Telegram Bot API."""
        url = f"{self.api_url}/sendPhoto"

        data = aiohttp.FormData()
        data.add_field("chat_id", str(self.chat_id))
        data.add_field(
            "photo",
            open(file_path, "rb"),
            filename=file_path.name,
            content_type="image/png",
        )
        if caption:
            data.add_field("caption", caption[:self.MAX_CAPTION_LENGTH])
            data.add_field("parse_mode", "HTML")

        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=data) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    return result.get("result")
                else:
                    error = await resp.text()
                    logger.error(f"Telegram photo send failed: {error[:300]}")
                    return None

    async def _send_video_file(
        self, file_path: Path, caption: str = ""
    ) -> Optional[dict[str, Any]]:
        """Send a video via Telegram Bot API."""
        url = f"{self.api_url}/sendVideo"

        data = aiohttp.FormData()
        data.add_field("chat_id", str(self.chat_id))
        data.add_field(
            "video",
            open(file_path, "rb"),
            filename=file_path.name,
            content_type="video/mp4",
        )
        if caption:
            data.add_field("caption", caption[:self.MAX_CAPTION_LENGTH])
            data.add_field("parse_mode", "HTML")
        data.add_field("supports_streaming", "true")

        timeout = aiohttp.ClientTimeout(total=300)  # 5 min for large videos
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(url, data=data) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    return result.get("result")
                else:
                    error = await resp.text()
                    logger.error(f"Telegram video send failed: {error[:300]}")
                    return None

    async def _send_document(
        self, file_path: Path, caption: str = ""
    ) -> Optional[dict[str, Any]]:
        """Send a file as document (for large files)."""
        url = f"{self.api_url}/sendDocument"

        data = aiohttp.FormData()
        data.add_field("chat_id", str(self.chat_id))
        data.add_field(
            "document",
            open(file_path, "rb"),
            filename=file_path.name,
        )
        if caption:
            data.add_field("caption", caption[:self.MAX_CAPTION_LENGTH])

        timeout = aiohttp.ClientTimeout(total=600)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(url, data=data) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    return result.get("result")
                else:
                    error = await resp.text()
                    logger.error(f"Telegram document send failed: {error[:300]}")
                    return None

    async def _get_updates(
        self, offset: int = 0, timeout: int = 5
    ) -> list[dict[str, Any]]:
        """Get updates from Telegram Bot API (for approval polling)."""
        url = f"{self.api_url}/getUpdates"
        params = {"offset": offset, "timeout": timeout}

        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data.get("result", [])
                return []

    def _format_report(
        self,
        run: PipelineRun,
        selected: Optional[ScoredTrend],
        top_10: list[ScoredTrend],
        content: Optional[ContentPackage],
    ) -> str:
        """Format the trend intelligence report for Telegram."""
        lines = []
        lines.append("<b>📊 EGYPT DAILY TREND REPORT</b>")
        lines.append(f"<i>{datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}</i>")
        lines.append(f"Run ID: <code>{run.run_id[:12]}</code>")
        lines.append("")

        if selected:
            lines.append("<b>🎯 SELECTED TREND</b>")
            lines.append(f"<b>{selected.trend.title}</b>")
            lines.append(f"Score: {selected.score.weighted_total:.3f}")
            lines.append(f"Sources: {', '.join(s.value for s in selected.trend.sources)}")
            lines.append(f"Why: {selected.trend.why_trending[:200]}")
            lines.append("")
        else:
            lines.append("⚠️ <b>No trend selected today.</b>")
            lines.append("All candidates were filtered out by safety/quality gates.")
            lines.append("")

        if content:
            lines.append("<b>📝 CONTENT PACKAGE</b>")
            lines.append(f"Hook: {content.hook}")
            lines.append(f"Angle: {content.content_angle[:200]}")
            lines.append("")
            lines.append(f"<b>Arabic Caption:</b>\n{content.caption_ar[:300]}")
            lines.append("")
            lines.append(f"<b>English Caption:</b>\n{content.caption_en[:300]}")
            lines.append("")
            lines.append(f"<b>Hashtags (AR):</b> {' '.join(content.hashtags_ar[:6])}")
            lines.append(f"<b>Hashtags (EN):</b> {' '.join(content.hashtags_en[:6])}")
            lines.append("")

        lines.append("<b>📈 TOP 10 TRENDS</b>")
        for i, t in enumerate(top_10[:10], 1):
            status = "✅" if t.selected else ("❌" if t.rejection_reason else "➖")
            lines.append(
                f"{status} {i}. [{t.score.weighted_total:.3f}] {t.trend.title[:40]}"
            )
            if t.rejection_reason:
                lines.append(f"   <i>{t.rejection_reason[:60]}</i>")

        lines.append("")

        # Run stats
        lines.append("<b>📋 RUN STATS</b>")
        lines.append(f"Status: {run.status.value}")
        lines.append(f"Trends analyzed: {run.normalized_trends_count}")
        if run.errors:
            lines.append(f"⚠️ Errors: {len(run.errors)}")
            for err in run.errors[:3]:
                lines.append(f"  - {err[:100]}")
        if run.warnings:
            lines.append(f"Warnings: {len(run.warnings)}")

        return "\n".join(lines)

    def _split_message(self, text: str) -> list[str]:
        """Split a message into chunks within Telegram's limit."""
        if len(text) <= self.MAX_MESSAGE_LENGTH:
            return [text]

        messages = []
        while text:
            if len(text) <= self.MAX_MESSAGE_LENGTH:
                messages.append(text)
                break
            # Find a good split point
            split_at = text.rfind("\n", 0, self.MAX_MESSAGE_LENGTH)
            if split_at < 0:
                split_at = self.MAX_MESSAGE_LENGTH
            messages.append(text[:split_at])
            text = text[split_at:].lstrip("\n")

        return messages
