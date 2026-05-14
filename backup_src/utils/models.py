"""Data models for the Egypt Daily Trend Automation System.

Defines all Pydantic models used across modules for type safety
and validation.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class TrendSource(str, Enum):
    """Sources from which trends can be collected."""
    GOOGLE_TRENDS = "google_trends"
    TWITTER = "twitter"
    TIKTOK = "tiktok"
    YOUTUBE = "youtube"
    INSTAGRAM = "instagram"
    NEWS = "news"
    MANUAL = "manual"


class SafetyLevel(str, Enum):
    """Safety classification levels."""
    SAFE = "safe"
    CAUTION = "caution"
    UNSAFE = "unsafe"
    BLOCKED = "blocked"


class ContentLanguage(str, Enum):
    """Supported content languages."""
    ARABIC = "ar"
    ENGLISH = "en"


class PlatformName(str, Enum):
    """Social media platforms."""
    FACEBOOK = "facebook"
    INSTAGRAM = "instagram"
    TIKTOK = "tiktok"
    TELEGRAM = "telegram"


class RunStatus(str, Enum):
    """Status of a pipeline run."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    AWAITING_APPROVAL = "awaiting_approval"


class RawTrendData(BaseModel):
    """Raw trend data as collected from a source."""
    source: TrendSource
    title: str
    description: str = ""
    keywords: list[str] = Field(default_factory=list)
    volume: Optional[float] = None
    velocity: Optional[float] = None
    region: str = "EG"
    language: str = "ar"
    url: Optional[str] = None
    raw_data: dict[str, Any] = Field(default_factory=dict)
    collected_at: datetime = Field(default_factory=datetime.utcnow)


class NormalizedTrend(BaseModel):
    """Trend data after normalization to a unified schema."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    title: str
    description: str = ""
    keywords: list[str] = Field(default_factory=list)
    sources: list[TrendSource] = Field(default_factory=list)
    why_trending: str = ""
    egypt_relevance: str = ""
    audience_fit: float = 0.0
    virality_potential: float = 0.0
    memeability: float = 0.0
    visual_potential: float = 0.0
    safety_risk: float = 0.0
    legal_ip_risk: float = 0.0
    brand_risk: float = 0.0
    confidence_score: float = 0.0
    normalized_volume: float = 0.0
    normalized_velocity: float = 0.0
    language: str = "ar"
    region: str = "EG"
    raw_sources: list[RawTrendData] = Field(default_factory=list)
    collected_at: datetime = Field(default_factory=datetime.utcnow)


class TrendScore(BaseModel):
    """Scoring breakdown for a trend."""
    trend_id: str
    virality_score: float = 0.0
    egypt_relevance_score: float = 0.0
    visual_potential_score: float = 0.0
    safety_score: float = 0.0
    memeability_score: float = 0.0
    audience_fit_score: float = 0.0
    weighted_total: float = 0.0
    penalties: list[str] = Field(default_factory=list)
    bonuses: list[str] = Field(default_factory=list)


class ScoredTrend(BaseModel):
    """A trend with its scoring information."""
    trend: NormalizedTrend
    score: TrendScore
    rank: int = 0
    selected: bool = False
    rejection_reason: Optional[str] = None


class SafetyCheckResult(BaseModel):
    """Result of a safety/compliance check."""
    passed: bool
    safety_level: SafetyLevel
    issues: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    blocked_categories: list[str] = Field(default_factory=list)
    risk_score: float = 0.0
    details: str = ""


class ContentPackage(BaseModel):
    """Complete content package for the selected trend."""
    trend_id: str
    trend_title: str
    content_angle: str = ""
    hook: str = ""
    concept_summary: str = ""

    # Image
    image_concept: str = ""
    image_prompt: str = ""
    image_style_notes: str = ""

    # Video
    video_concept: str = ""
    video_prompt: str = ""
    video_scenes: list[str] = Field(default_factory=list)
    video_pacing: str = ""
    video_hook: str = ""

    # Captions
    caption_ar: str = ""
    caption_en: str = ""

    # Hashtags
    hashtags_ar: list[str] = Field(default_factory=list)
    hashtags_en: list[str] = Field(default_factory=list)

    # Platform variants
    platform_variants: dict[str, dict[str, str]] = Field(default_factory=dict)

    # CTA
    cta_ar: str = ""
    cta_en: str = ""

    created_at: datetime = Field(default_factory=datetime.utcnow)


class GeneratedAsset(BaseModel):
    """A generated media asset (image or video)."""
    asset_type: str  # "image" or "video"
    file_path: str
    prompt_used: str
    generation_params: dict[str, Any] = Field(default_factory=dict)
    attempts: int = 1
    success: bool = False
    error_message: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class DeliveryResult(BaseModel):
    """Result of a delivery/publish action."""
    platform: PlatformName
    success: bool
    message_id: Optional[str] = None
    post_url: Optional[str] = None
    error_message: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    delivered_at: datetime = Field(default_factory=datetime.utcnow)


class PipelineRun(BaseModel):
    """Complete record of a single pipeline run."""
    run_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    started_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    status: RunStatus = RunStatus.PENDING
    dry_run: bool = False

    # Data collected
    raw_trends_count: int = 0
    normalized_trends_count: int = 0
    scored_trends: list[ScoredTrend] = Field(default_factory=list)
    selected_trend: Optional[ScoredTrend] = None

    # Generated content
    content_package: Optional[ContentPackage] = None
    safety_check: Optional[SafetyCheckResult] = None
    generated_image: Optional[GeneratedAsset] = None
    generated_video: Optional[GeneratedAsset] = None

    # Delivery results
    telegram_delivery: Optional[DeliveryResult] = None
    platform_deliveries: list[DeliveryResult] = Field(default_factory=list)

    # Errors
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    def mark_completed(self, status: RunStatus = RunStatus.COMPLETED) -> None:
        """Mark the run as completed."""
        self.completed_at = datetime.utcnow()
        self.status = status
