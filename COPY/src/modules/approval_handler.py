"""Approval handler module.

Manages the approval workflow when approval_mode is enabled.
Sends content for review via Telegram and waits for approval
before proceeding to publishing.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Optional

from src.modules.config_manager import get_config
from src.modules.logger import get_logger
from src.modules.telegram_delivery import TelegramDelivery
from src.utils.models import ContentPackage, GeneratedAsset

logger = get_logger("approval_handler")


class ApprovalHandler:
    """Handles content approval workflow.

    When approval_mode is True:
    1. Sends content preview to Telegram
    2. Waits for /approve or /reject command
    3. Returns approval decision

    When approval_mode is False:
    - Auto-approves all content (bypass)
    """

    def __init__(self, telegram: TelegramDelivery) -> None:
        self.config = get_config()
        self.telegram = telegram
        self.approval_mode = self.config.approval_mode
        self.timeout_minutes = self.config.get(
            "approval.timeout_minutes", 120
        )

    async def request_approval(
        self,
        content: ContentPackage,
        image: Optional[GeneratedAsset],
        video: Optional[GeneratedAsset],
        run_id: str,
    ) -> bool:
        """Request approval for content before publishing.

        Args:
            content: Content package to approve.
            image: Generated image (optional, sent as preview).
            video: Generated video (optional, sent as preview).
            run_id: Current run ID.

        Returns:
            True if approved (or auto-approved), False if rejected/timed out.
        """
        if not self.approval_mode:
            logger.info("Approval mode disabled - auto-approving content")
            return True

        logger.info(
            f"Approval mode enabled. Requesting approval "
            f"(timeout: {self.timeout_minutes} min)..."
        )

        # Send content preview
        await self._send_preview(content, image, video, run_id)

        # Send approval request with instructions
        message_id = await self.telegram.send_approval_request(content, run_id)

        if not message_id:
            logger.error("Failed to send approval request")
            return False

        logger.info(
            f"Approval request sent (message: {message_id}). "
            f"Waiting for response..."
        )

        # Wait for approval
        approved = await self.telegram.check_approval(
            run_id, self.timeout_minutes
        )

        if approved:
            logger.info("Content APPROVED for publishing")
            # Send confirmation
            await self.telegram._send_message(
                "✅ Content approved. Proceeding to publish...",
                parse_mode="HTML",
            )
        else:
            logger.info("Content REJECTED or timed out")

        return approved

    async def _send_preview(
        self,
        content: ContentPackage,
        image: Optional[GeneratedAsset],
        video: Optional[GeneratedAsset],
        run_id: str,
    ) -> None:
        """Send content preview to Telegram for review."""
        # Send image preview
        if image and image.success:
            preview_caption = (
                f"🖼 IMAGE PREVIEW\n"
                f"Trend: {content.trend_title}\n"
                f"Run: {run_id[:12]}"
            )
            await self.telegram.send_image(image, preview_caption)

        # Send video preview
        if video and video.success:
            video_caption = (
                f"🎬 VIDEO PREVIEW\n"
                f"Trend: {content.trend_title}\n"
                f"Run: {run_id[:12]}"
            )
            await self.telegram.send_video(video, video_caption)

        # Send content details
        detail_msg = self._format_preview_details(content, run_id)
        await self.telegram._send_message(detail_msg, parse_mode="HTML")

    def _format_preview_details(
        self, content: ContentPackage, run_id: str
    ) -> str:
        """Format content details for preview message."""
        lines = [
            "<b>📋 CONTENT PREVIEW FOR APPROVAL</b>",
            f"<b>Run ID:</b> <code>{run_id[:12]}</code>",
            "",
            f"<b>Trend:</b> {content.trend_title}",
            f"<b>Angle:</b> {content.content_angle[:200]}",
            f"<b>Hook:</b> {content.hook}",
            "",
            "<b>Arabic Caption:</b>",
            content.caption_ar[:300],
            "",
            "<b>English Caption:</b>",
            content.caption_en[:300],
            "",
            f"<b>Hashtags (AR):</b> {' '.join(content.hashtags_ar[:6])}",
            f"<b>Hashtags (EN):</b> {' '.join(content.hashtags_en[:6])}",
            "",
            "<b>Image Prompt:</b>",
            f"<i>{content.image_prompt[:200]}</i>",
            "",
            "<b>Video Scenes:</b>",
        ]

        for scene in content.video_scenes[:4]:
            lines.append(f"  • {scene[:80]}")

        lines.append("")
        lines.append(
            f"Reply with <code>/approve {run_id[:12]}</code> or "
            f"<code>/reject {run_id[:12]}</code>"
        )

        return "\n".join(lines)
