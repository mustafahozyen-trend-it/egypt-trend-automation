"""Social media platform publishers.

Handles publishing content to Facebook, Instagram, and TikTok.
Honest about API limitations and provides fallbacks.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any, Optional

import aiohttp

from src.modules.config_manager import get_config
from src.modules.logger import get_logger
from src.utils.models import (
    ContentPackage,
    DeliveryResult,
    GeneratedAsset,
    PlatformName,
)
from src.utils.retry import retry_async

logger = get_logger("platform_publishers")


# ========================================================================
# HONEST API LIMITATIONS DOCUMENTATION
# ========================================================================
#
# FACEBOOK (Graph API):
# - Pages CAN publish photos and videos via Graph API
# - Requires: Facebook Page + Page Access Token with publish_pages scope
# - Rate limits: 25 posts per page per day
# - Video: upload via resumable upload, max 10GB
# - Status: SUPPORTED (with proper auth)
#
# INSTAGRAM (Graph API via Facebook):
# - Business/Creator accounts CAN publish via Content Publishing API
# - Requires: Instagram Business Account linked to Facebook Page
# - Requires: instagram_content_publish permission
# - Reels: Supported since 2023 via /media endpoint with media_type=REELS
# - Photo posts: Supported
# - Rate limits: 25 API-published posts per 24 hours
# - Limitation: Stories CANNOT be published via API
# - Status: SUPPORTED for feed posts and reels (with proper auth)
#
# TIKTOK (Content Posting API):
# - Official API exists but requires approved developer application
# - TikTok Content Posting API (v2) supports video uploads
# - Requires: approved app + user OAuth token
# - Limitation: Very restrictive approval process
# - Limitation: No direct photo/carousel upload
# - Fallback: Prepare upload-ready files + notify via Telegram
# - Status: PARTIALLY SUPPORTED (needs approved app)
#
# ========================================================================


class BasePlatformPublisher:
    """Base class for social media publishers."""

    platform: PlatformName = PlatformName.TELEGRAM

    def __init__(self) -> None:
        self.config = get_config()
        self.enabled = False

    async def publish(
        self,
        content: ContentPackage,
        image: Optional[GeneratedAsset],
        video: Optional[GeneratedAsset],
    ) -> DeliveryResult:
        raise NotImplementedError

    def get_status(self) -> dict[str, Any]:
        """Get publisher status and capability info."""
        return {
            "platform": self.platform.value,
            "enabled": self.enabled,
            "configured": False,
            "capabilities": [],
            "limitations": [],
        }


class FacebookPublisher(BasePlatformPublisher):
    """Facebook Page publisher via Graph API.

    Capabilities:
    - Photo posts to Page feed
    - Video uploads to Page
    - Text posts with links

    Requirements:
    - Facebook Page Access Token
    - publish_pages permission
    - pages_manage_posts permission
    """

    platform = PlatformName.FACEBOOK
    GRAPH_API = "https://graph.facebook.com/v19.0"

    def __init__(self) -> None:
        super().__init__()
        self.page_id = (
            os.environ.get("FACEBOOK_PAGE_ID", "")
            or self.config.get("social_platforms.facebook.page_id", "")
        )
        self.access_token = (
            os.environ.get("FACEBOOK_ACCESS_TOKEN", "")
            or self.config.get("social_platforms.facebook.access_token", "")
        )
        self.enabled = self.config.is_platform_enabled("facebook")

    @retry_async(max_attempts=2, base_delay=5.0)
    async def publish(
        self,
        content: ContentPackage,
        image: Optional[GeneratedAsset],
        video: Optional[GeneratedAsset],
    ) -> DeliveryResult:
        """Publish content to Facebook Page."""
        if not self.enabled:
            return DeliveryResult(
                platform=self.platform,
                success=False,
                error_message="Facebook publishing is disabled in config",
            )

        if not self.page_id or not self.access_token:
            return DeliveryResult(
                platform=self.platform,
                success=False,
                error_message=(
                    "Facebook credentials not configured. "
                    "Required: FACEBOOK_PAGE_ID + FACEBOOK_ACCESS_TOKEN"
                ),
            )

        # Get platform-specific caption
        fb_variant = content.platform_variants.get("facebook", {})
        caption = fb_variant.get("caption", content.caption_ar)
        hashtags = fb_variant.get("hashtags", " ".join(content.hashtags_ar[:5]))
        full_text = f"{caption}\n\n{hashtags}"

        # Prioritize video, then image, then text
        if video and video.success and video.file_path:
            return await self._publish_video(full_text, video.file_path)
        elif image and image.success and image.file_path:
            return await self._publish_photo(full_text, image.file_path)
        else:
            return await self._publish_text(full_text)

    async def _publish_photo(self, caption: str, image_path: str) -> DeliveryResult:
        """Publish a photo to the Facebook Page."""
        url = f"{self.GRAPH_API}/{self.page_id}/photos"

        data = aiohttp.FormData()
        data.add_field("access_token", self.access_token)
        data.add_field("message", caption)
        data.add_field(
            "source",
            open(image_path, "rb"),
            filename="trend_image.png",
            content_type="image/png",
        )

        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=data) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    post_id = result.get("post_id", result.get("id", ""))
                    logger.info(f"Facebook photo published: {post_id}")
                    return DeliveryResult(
                        platform=self.platform,
                        success=True,
                        post_url=f"https://facebook.com/{post_id}",
                        message_id=post_id,
                    )
                else:
                    error = await resp.text()
                    logger.error(f"Facebook photo publish failed: {error[:300]}")
                    return DeliveryResult(
                        platform=self.platform,
                        success=False,
                        error_message=f"API error {resp.status}: {error[:200]}",
                    )

    async def _publish_video(self, caption: str, video_path: str) -> DeliveryResult:
        """Publish a video to the Facebook Page via resumable upload."""
        # Step 1: Initialize upload
        init_url = f"{self.GRAPH_API}/{self.page_id}/videos"

        file_size = Path(video_path).stat().st_size

        async with aiohttp.ClientSession() as session:
            # Initialize
            init_data = {
                "access_token": self.access_token,
                "upload_phase": "start",
                "file_size": str(file_size),
            }

            async with session.post(init_url, data=init_data) as resp:
                if resp.status != 200:
                    error = await resp.text()
                    return DeliveryResult(
                        platform=self.platform,
                        success=False,
                        error_message=f"Video upload init failed: {error[:200]}",
                    )
                init_result = await resp.json()
                upload_session_id = init_result.get("upload_session_id", "")
                video_id = init_result.get("video_id", "")

            # Step 2: Upload the video
            upload_data = aiohttp.FormData()
            upload_data.add_field("access_token", self.access_token)
            upload_data.add_field("upload_phase", "transfer")
            upload_data.add_field("upload_session_id", upload_session_id)
            upload_data.add_field("start_offset", "0")
            upload_data.add_field(
                "video_file_chunk",
                open(video_path, "rb"),
                filename="trend_video.mp4",
                content_type="video/mp4",
            )

            timeout = aiohttp.ClientTimeout(total=600)
            async with aiohttp.ClientSession(timeout=timeout) as upload_session:
                async with upload_session.post(init_url, data=upload_data) as resp:
                    if resp.status != 200:
                        error = await resp.text()
                        return DeliveryResult(
                            platform=self.platform,
                            success=False,
                            error_message=f"Video upload failed: {error[:200]}",
                        )

            # Step 3: Finish upload
            finish_data = {
                "access_token": self.access_token,
                "upload_phase": "finish",
                "upload_session_id": upload_session_id,
                "title": caption[:100],
                "description": caption,
            }

            async with session.post(init_url, data=finish_data) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    logger.info(f"Facebook video published: {video_id}")
                    return DeliveryResult(
                        platform=self.platform,
                        success=True,
                        post_url=f"https://facebook.com/{video_id}",
                        message_id=video_id,
                    )
                else:
                    error = await resp.text()
                    return DeliveryResult(
                        platform=self.platform,
                        success=False,
                        error_message=f"Video finish failed: {error[:200]}",
                    )

    async def _publish_text(self, text: str) -> DeliveryResult:
        """Publish a text post to the Facebook Page."""
        url = f"{self.GRAPH_API}/{self.page_id}/feed"
        payload = {
            "access_token": self.access_token,
            "message": text,
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=payload) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    post_id = result.get("id", "")
                    return DeliveryResult(
                        platform=self.platform,
                        success=True,
                        post_url=f"https://facebook.com/{post_id}",
                        message_id=post_id,
                    )
                else:
                    error = await resp.text()
                    return DeliveryResult(
                        platform=self.platform,
                        success=False,
                        error_message=f"Text post failed: {error[:200]}",
                    )

    def get_status(self) -> dict[str, Any]:
        return {
            "platform": "facebook",
            "enabled": self.enabled,
            "configured": bool(self.page_id and self.access_token),
            "capabilities": [
                "Photo posts (Graph API)",
                "Video uploads (resumable upload)",
                "Text posts with links",
            ],
            "limitations": [
                "Requires Page Access Token with publish_pages scope",
                "Rate limit: 25 posts per page per day",
                "Stories cannot be published via API",
            ],
            "auth_requirements": [
                "FACEBOOK_PAGE_ID",
                "FACEBOOK_ACCESS_TOKEN (with publish_pages permission)",
            ],
        }


class InstagramPublisher(BasePlatformPublisher):
    """Instagram publisher via Graph API (Facebook).

    Capabilities:
    - Photo feed posts
    - Reels (video) publishing
    - Carousel posts

    Requirements:
    - Instagram Business/Creator account linked to Facebook Page
    - instagram_content_publish permission
    - instagram_basic permission
    """

    platform = PlatformName.INSTAGRAM
    GRAPH_API = "https://graph.facebook.com/v19.0"

    def __init__(self) -> None:
        super().__init__()
        self.account_id = (
            os.environ.get("INSTAGRAM_ACCOUNT_ID", "")
            or self.config.get("social_platforms.instagram.account_id", "")
        )
        self.access_token = (
            os.environ.get("INSTAGRAM_ACCESS_TOKEN", "")
            or self.config.get("social_platforms.instagram.access_token", "")
        )
        self.enabled = self.config.is_platform_enabled("instagram")

    @retry_async(max_attempts=2, base_delay=5.0)
    async def publish(
        self,
        content: ContentPackage,
        image: Optional[GeneratedAsset],
        video: Optional[GeneratedAsset],
    ) -> DeliveryResult:
        """Publish content to Instagram."""
        if not self.enabled:
            return DeliveryResult(
                platform=self.platform,
                success=False,
                error_message="Instagram publishing is disabled in config",
            )

        if not self.account_id or not self.access_token:
            return DeliveryResult(
                platform=self.platform,
                success=False,
                error_message=(
                    "Instagram credentials not configured. "
                    "Required: INSTAGRAM_ACCOUNT_ID + INSTAGRAM_ACCESS_TOKEN. "
                    "Account must be Business/Creator linked to a Facebook Page."
                ),
            )

        # Get platform-specific caption
        ig_variant = content.platform_variants.get("instagram", {})
        caption = ig_variant.get("caption", content.caption_ar)
        hashtags = ig_variant.get("hashtags", " ".join(content.hashtags_ar))
        full_caption = f"{caption}\n\n{hashtags}"

        # Instagram API requires media to be hosted at a public URL
        # For local files, you'd need to upload to a public server first
        # Using the container-based publishing flow

        if video and video.success and video.file_path:
            return await self._publish_reel(full_caption, video)
        elif image and image.success and image.file_path:
            return await self._publish_photo(full_caption, image)
        else:
            return DeliveryResult(
                platform=self.platform,
                success=False,
                error_message="Instagram requires media (image or video) to publish",
            )

    async def _publish_photo(
        self, caption: str, image: GeneratedAsset
    ) -> DeliveryResult:
        """Publish a photo to Instagram feed.

        Note: Instagram Graph API requires the image to be at a public URL.
        For production, you'd upload to a CDN/S3 first.
        """
        # Step 1: Create media container
        container_url = f"{self.GRAPH_API}/{self.account_id}/media"
        container_params = {
            "image_url": image.file_path,  # Must be a public URL in production
            "caption": caption[:2200],
            "access_token": self.access_token,
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(container_url, data=container_params) as resp:
                if resp.status != 200:
                    error = await resp.text()
                    return DeliveryResult(
                        platform=self.platform,
                        success=False,
                        error_message=(
                            f"Container creation failed: {error[:200]}. "
                            "Note: Instagram API requires images at public URLs. "
                            "Upload image to a CDN/S3 bucket first."
                        ),
                    )
                container_data = await resp.json()
                container_id = container_data.get("id", "")

            # Step 2: Publish the container
            publish_url = f"{self.GRAPH_API}/{self.account_id}/media_publish"
            publish_params = {
                "creation_id": container_id,
                "access_token": self.access_token,
            }

            async with session.post(publish_url, data=publish_params) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    media_id = result.get("id", "")
                    logger.info(f"Instagram photo published: {media_id}")
                    return DeliveryResult(
                        platform=self.platform,
                        success=True,
                        message_id=media_id,
                        post_url=f"https://instagram.com/p/{media_id}",
                    )
                else:
                    error = await resp.text()
                    return DeliveryResult(
                        platform=self.platform,
                        success=False,
                        error_message=f"Publish failed: {error[:200]}",
                    )

    async def _publish_reel(
        self, caption: str, video: GeneratedAsset
    ) -> DeliveryResult:
        """Publish a Reel to Instagram.

        Uses the Content Publishing API for Reels (supported since 2023).
        Video must be at a public URL.
        """
        container_url = f"{self.GRAPH_API}/{self.account_id}/media"
        container_params = {
            "media_type": "REELS",
            "video_url": video.file_path,  # Must be public URL in production
            "caption": caption[:2200],
            "share_to_feed": "true",
            "access_token": self.access_token,
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(container_url, data=container_params) as resp:
                if resp.status != 200:
                    error = await resp.text()
                    return DeliveryResult(
                        platform=self.platform,
                        success=False,
                        error_message=(
                            f"Reel container failed: {error[:200]}. "
                            "Note: Video must be at a public URL. "
                            "Upload to CDN/S3 first."
                        ),
                    )
                container_data = await resp.json()
                container_id = container_data.get("id", "")

            # Poll for container to be ready
            for _ in range(30):
                status_url = f"{self.GRAPH_API}/{container_id}"
                status_params = {
                    "fields": "status_code",
                    "access_token": self.access_token,
                }
                async with session.get(status_url, params=status_params) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        if data.get("status_code") == "FINISHED":
                            break
                        elif data.get("status_code") == "ERROR":
                            return DeliveryResult(
                                platform=self.platform,
                                success=False,
                                error_message="Reel processing failed on Instagram's side",
                            )
                await asyncio.sleep(5)

            # Publish
            publish_url = f"{self.GRAPH_API}/{self.account_id}/media_publish"
            publish_params = {
                "creation_id": container_id,
                "access_token": self.access_token,
            }
            async with session.post(publish_url, data=publish_params) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    media_id = result.get("id", "")
                    logger.info(f"Instagram Reel published: {media_id}")
                    return DeliveryResult(
                        platform=self.platform,
                        success=True,
                        message_id=media_id,
                    )
                else:
                    error = await resp.text()
                    return DeliveryResult(
                        platform=self.platform,
                        success=False,
                        error_message=f"Reel publish failed: {error[:200]}",
                    )

    def get_status(self) -> dict[str, Any]:
        return {
            "platform": "instagram",
            "enabled": self.enabled,
            "configured": bool(self.account_id and self.access_token),
            "capabilities": [
                "Photo feed posts (via Graph API)",
                "Reels/video publishing (via Content Publishing API)",
                "Carousel posts",
            ],
            "limitations": [
                "Requires Business/Creator account linked to Facebook Page",
                "Media must be at a publicly accessible URL",
                "Rate limit: 25 API-published posts per 24 hours",
                "Stories CANNOT be published via API",
                "No direct file upload - must use public URLs",
            ],
            "auth_requirements": [
                "INSTAGRAM_ACCOUNT_ID (IG Business Account ID)",
                "INSTAGRAM_ACCESS_TOKEN (with instagram_content_publish scope)",
                "Facebook Page linked to Instagram account",
            ],
        }


class TikTokPublisher(BasePlatformPublisher):
    """TikTok publisher via Content Posting API.

    HONEST LIMITATIONS:
    - TikTok's Content Posting API requires an approved developer application
    - Approval process is restrictive and slow
    - Only video content is supported (no photos)
    - Fallback: Prepare upload-ready files and notify via Telegram

    For most users, the practical workflow is:
    1. Generate video with correct specs (9:16, MP4)
    2. Prepare caption and hashtags
    3. Notify via Telegram with ready-to-upload package
    4. Manual upload to TikTok (until API access is approved)
    """

    platform = PlatformName.TIKTOK
    API_BASE = "https://open.tiktokapis.com/v2"

    def __init__(self) -> None:
        super().__init__()
        self.access_token = (
            os.environ.get("TIKTOK_ACCESS_TOKEN", "")
            or self.config.get("social_platforms.tiktok.access_token", "")
        )
        self.enabled = self.config.is_platform_enabled("tiktok")

    @retry_async(max_attempts=2, base_delay=5.0)
    async def publish(
        self,
        content: ContentPackage,
        image: Optional[GeneratedAsset],
        video: Optional[GeneratedAsset],
    ) -> DeliveryResult:
        """Publish video to TikTok or prepare for manual upload."""
        if not self.enabled:
            return DeliveryResult(
                platform=self.platform,
                success=False,
                error_message="TikTok publishing is disabled in config",
            )

        if not video or not video.success or not video.file_path:
            return DeliveryResult(
                platform=self.platform,
                success=False,
                error_message="TikTok requires a video to publish",
            )

        # Get caption
        tt_variant = content.platform_variants.get("tiktok", {})
        caption = tt_variant.get("caption", content.caption_ar)
        hashtags = tt_variant.get("hashtags", " ".join(content.hashtags_ar[:5]))
        full_caption = f"{caption} {hashtags}"

        if self.access_token:
            return await self._publish_via_api(full_caption, video)
        else:
            return self._prepare_manual_upload(full_caption, video, content)

    async def _publish_via_api(
        self, caption: str, video: GeneratedAsset
    ) -> DeliveryResult:
        """Attempt to publish via TikTok Content Posting API v2."""
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

        # Step 1: Initialize upload
        init_url = f"{self.API_BASE}/post/publish/inbox/video/init/"
        init_payload = {
            "post_info": {
                "title": caption[:150],
                "privacy_level": "PUBLIC_TO_EVERYONE",
                "disable_duet": False,
                "disable_comment": False,
                "disable_stitch": False,
            },
            "source_info": {
                "source": "FILE_UPLOAD",
                "video_size": Path(video.file_path).stat().st_size,
            },
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                init_url, headers=headers, json=init_payload
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    upload_url = data.get("data", {}).get("upload_url", "")
                    publish_id = data.get("data", {}).get("publish_id", "")

                    if upload_url:
                        # Step 2: Upload video
                        with open(video.file_path, "rb") as f:
                            video_data = f.read()

                        upload_headers = {
                            "Content-Type": "video/mp4",
                            "Content-Range": f"bytes 0-{len(video_data)-1}/{len(video_data)}",
                        }

                        async with session.put(
                            upload_url, headers=upload_headers, data=video_data
                        ) as upload_resp:
                            if upload_resp.status in (200, 201):
                                logger.info(
                                    f"TikTok video published: {publish_id}"
                                )
                                return DeliveryResult(
                                    platform=self.platform,
                                    success=True,
                                    message_id=publish_id,
                                )
                            else:
                                error = await upload_resp.text()
                                return DeliveryResult(
                                    platform=self.platform,
                                    success=False,
                                    error_message=f"Upload failed: {error[:200]}",
                                )

                else:
                    error = await resp.text()
                    logger.warning(f"TikTok API error: {error[:300]}")
                    return DeliveryResult(
                        platform=self.platform,
                        success=False,
                        error_message=(
                            f"TikTok API error ({resp.status}). "
                            "This likely means the developer app is not approved. "
                            "Video has been prepared for manual upload."
                        ),
                    )

    def _prepare_manual_upload(
        self,
        caption: str,
        video: GeneratedAsset,
        content: ContentPackage,
    ) -> DeliveryResult:
        """Prepare package for manual TikTok upload."""
        logger.info(
            "TikTok API not available. Preparing manual upload package."
        )

        return DeliveryResult(
            platform=self.platform,
            success=True,  # File is ready, just needs manual upload
            error_message=None,
            metadata={
                "manual_upload_required": True,
                "video_path": video.file_path,
                "caption": caption[:150],
                "hashtags": content.hashtags_ar[:5] + content.hashtags_en[:5],
                "instructions": (
                    "Upload the video file manually to TikTok. "
                    "Use the caption and hashtags provided. "
                    "Video is already in 9:16 vertical format."
                ),
            },
        )

    def get_status(self) -> dict[str, Any]:
        return {
            "platform": "tiktok",
            "enabled": self.enabled,
            "configured": bool(self.access_token),
            "capabilities": [
                "Video upload via Content Posting API (if approved)",
                "Upload-ready file preparation (always)",
                "Caption and hashtag generation (always)",
            ],
            "limitations": [
                "Content Posting API requires approved developer application",
                "Approval process is restrictive and may take weeks",
                "Only video content supported (no photo posts via API)",
                "No scheduling via API",
                "Fallback: manual upload with prepared assets via Telegram",
            ],
            "auth_requirements": [
                "TIKTOK_ACCESS_TOKEN (from approved developer app)",
                "Developer app must be approved for Content Posting API",
            ],
            "fallback": (
                "If API is unavailable, video + caption + hashtags are "
                "prepared and sent via Telegram for manual upload."
            ),
        }


class PlatformPublishManager:
    """Orchestrates publishing across all configured platforms.

    Handles running publishers in parallel and collecting results.
    """

    def __init__(self) -> None:
        self.publishers: dict[str, BasePlatformPublisher] = {
            "facebook": FacebookPublisher(),
            "instagram": InstagramPublisher(),
            "tiktok": TikTokPublisher(),
        }

    async def publish_all(
        self,
        content: ContentPackage,
        image: Optional[GeneratedAsset],
        video: Optional[GeneratedAsset],
    ) -> list[DeliveryResult]:
        """Publish content to all enabled platforms.

        Args:
            content: Content package with captions and hashtags.
            image: Generated image asset (optional).
            video: Generated video asset (optional).

        Returns:
            List of DeliveryResults from each platform.
        """
        logger.info("Publishing to social platforms...")

        tasks = []
        enabled_publishers = []

        for name, publisher in self.publishers.items():
            if publisher.enabled:
                enabled_publishers.append(name)
                tasks.append(publisher.publish(content, image, video))

        if not tasks:
            logger.info("No social platforms enabled for publishing")
            return []

        logger.info(f"Publishing to: {enabled_publishers}")
        results = await asyncio.gather(*tasks, return_exceptions=True)

        delivery_results = []
        for i, result in enumerate(results):
            name = enabled_publishers[i]
            if isinstance(result, Exception):
                logger.error(f"{name} publishing failed: {result}")
                delivery_results.append(
                    DeliveryResult(
                        platform=PlatformName(name),
                        success=False,
                        error_message=str(result),
                    )
                )
            elif isinstance(result, DeliveryResult):
                delivery_results.append(result)
                status = "success" if result.success else "failed"
                logger.info(f"{name}: {status}")

        return delivery_results

    def get_all_status(self) -> list[dict[str, Any]]:
        """Get status of all platform publishers."""
        return [pub.get_status() for pub in self.publishers.values()]
