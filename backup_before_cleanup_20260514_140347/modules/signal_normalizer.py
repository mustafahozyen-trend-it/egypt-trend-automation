"""Signal normalizer for heterogeneous trend data.

Converts raw trend data from multiple sources into a unified
NormalizedTrend schema with consistent scoring dimensions.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from src.modules.config_manager import get_config
from src.modules.logger import get_logger
from src.utils.models import NormalizedTrend, RawTrendData, TrendSource

logger = get_logger("signal_normalizer")


class SignalNormalizer:
    """Normalizes heterogeneous trend data into a unified schema.

    Handles:
    - Deduplication across sources
    - Volume normalization to 0-1 scale
    - Velocity estimation
    - Source reliability weighting
    - Initial signal scoring
    """

    # Source reliability weights
    SOURCE_WEIGHTS: dict[TrendSource, float] = {
        TrendSource.GOOGLE_TRENDS: 1.0,
        TrendSource.TWITTER: 0.85,
        TrendSource.TIKTOK: 0.80,
        TrendSource.YOUTUBE: 0.75,
        TrendSource.NEWS: 0.70,
        TrendSource.INSTAGRAM: 0.65,
        TrendSource.MANUAL: 0.50,
    }

    # Egypt-relevance keywords (Arabic + English)
    EGYPT_KEYWORDS = {
        "مصر", "القاهرة", "الاسكندرية", "مصري", "مصرية", "المصريين",
        "النيل", "الاهرامات", "الجيزة", "شرم الشيخ", "الغردقة",
        "egypt", "cairo", "egyptian", "alexandria", "giza", "nile",
        "sharm el sheikh", "hurghada", "aswan", "luxor",
        "الأهلي", "الزمالك", "المنتخب", "الدوري المصري",
        "al ahly", "zamalek", "pharaohs",
    }

    # Visual content keywords
    VISUAL_KEYWORDS = {
        "صورة", "فيديو", "تصوير", "تصميم", "فن", "رقص", "أزياء",
        "photo", "video", "art", "design", "dance", "fashion",
        "challenge", "تحدي", "trend", "ترند", "ميم", "meme",
        "aesthetic", "food", "travel", "makeup", "tutorial",
    }

    # High memeability keywords
    MEME_KEYWORDS = {
        "ميم", "كوميدي", "ضحك", "نكتة", "مقلب", "ترند",
        "meme", "funny", "comedy", "joke", "prank", "trend",
        "viral", "challenge", "تحدي", "فيروسي",
    }

    def __init__(self) -> None:
        self.config = get_config()

    def normalize(self, raw_trends: list[RawTrendData]) -> list[NormalizedTrend]:
        """Normalize and deduplicate raw trend data.

        Args:
            raw_trends: List of raw trend data from all collectors.

        Returns:
            List of normalized, deduplicated trends.
        """
        logger.info(f"Normalizing {len(raw_trends)} raw trends...")

        # Step 1: Group by similar title
        grouped = self._group_similar_trends(raw_trends)
        logger.info(f"Grouped into {len(grouped)} unique trends")

        # Step 2: Find volume range for normalization
        all_volumes = [t.volume for t in raw_trends if t.volume and t.volume > 0]
        max_volume = max(all_volumes) if all_volumes else 1.0
        min_volume = min(all_volumes) if all_volumes else 0.0

        # Step 3: Normalize each group
        normalized: list[NormalizedTrend] = []
        for key, raw_group in grouped.items():
            trend = self._normalize_group(raw_group, min_volume, max_volume)
            if trend:
                normalized.append(trend)

        logger.info(f"Produced {len(normalized)} normalized trends")
        return normalized

    def _group_similar_trends(
        self, trends: list[RawTrendData]
    ) -> dict[str, list[RawTrendData]]:
        """Group trends by similar titles.

        Uses lowercased, cleaned title as key for grouping.
        """
        groups: dict[str, list[RawTrendData]] = defaultdict(list)

        for trend in trends:
            key = self._normalize_title(trend.title)
            if key:
                groups[key].append(trend)

        return dict(groups)

    def _normalize_title(self, title: str) -> str:
        """Normalize a trend title for comparison.

        Removes special characters, lowercases, trims whitespace.
        """
        # Remove hashtag symbols
        cleaned = title.replace("#", "").strip()
        # Remove extra whitespace
        cleaned = re.sub(r"\s+", " ", cleaned)
        # Lowercase for grouping (but preserve original)
        return cleaned.lower().strip()

    def _normalize_group(
        self,
        raw_group: list[RawTrendData],
        min_volume: float,
        max_volume: float,
    ) -> NormalizedTrend | None:
        """Convert a group of similar raw trends into one NormalizedTrend."""
        if not raw_group:
            return None

        # Use the most detailed entry as the primary
        primary = max(raw_group, key=lambda t: len(t.description or ""))

        # Aggregate sources
        sources = list(set(t.source for t in raw_group))

        # Aggregate keywords
        all_keywords = []
        for t in raw_group:
            all_keywords.extend(t.keywords)
        unique_keywords = list(set(all_keywords))[:20]

        # Normalize volume (0-1 scale)
        volumes = [t.volume for t in raw_group if t.volume and t.volume > 0]
        max_vol = max(volumes) if volumes else 0.0
        vol_range = max_volume - min_volume
        normalized_volume = (max_vol - min_volume) / vol_range if vol_range > 0 else 0.5

        # Calculate velocity (rate of change signals)
        velocities = [t.velocity for t in raw_group if t.velocity and t.velocity > 0]
        normalized_velocity = min(sum(velocities) / max(len(velocities), 1) / 100, 1.0) if velocities else 0.3

        # Multi-source bonus
        source_count = len(sources)
        source_bonus = min(source_count * 0.15, 0.6)

        # Egypt relevance estimation
        egypt_relevance = self._estimate_egypt_relevance(primary, raw_group)

        # Visual potential estimation
        visual_potential = self._estimate_visual_potential(primary, unique_keywords)

        # Memeability estimation
        memeability = self._estimate_memeability(primary, unique_keywords)

        # Audience fit
        audience_fit = self._estimate_audience_fit(primary, sources)

        # Virality potential
        virality = min(
            normalized_volume * 0.4
            + normalized_velocity * 0.3
            + source_bonus
            + memeability * 0.15,
            1.0,
        )

        # Confidence based on data richness
        confidence = self._calculate_confidence(raw_group, sources)

        return NormalizedTrend(
            title=primary.title,
            description=primary.description or self._build_description(raw_group),
            keywords=unique_keywords,
            sources=sources,
            why_trending=self._infer_why_trending(raw_group),
            egypt_relevance=f"Score: {egypt_relevance:.2f}",
            audience_fit=audience_fit,
            virality_potential=virality,
            memeability=memeability,
            visual_potential=visual_potential,
            safety_risk=0.0,  # Set by safety gate later
            legal_ip_risk=0.0,
            brand_risk=0.0,
            confidence_score=confidence,
            normalized_volume=normalized_volume,
            normalized_velocity=normalized_velocity,
            language=primary.language,
            region=primary.region,
            raw_sources=raw_group,
        )

    def _estimate_egypt_relevance(
        self, primary: RawTrendData, group: list[RawTrendData]
    ) -> float:
        """Estimate how relevant a trend is to Egypt."""
        score = 0.0

        # Check title and description for Egypt keywords
        text = f"{primary.title} {primary.description}".lower()
        for kw in self.EGYPT_KEYWORDS:
            if kw.lower() in text:
                score += 0.3
                break

        # Check keywords
        all_kw_text = " ".join(
            kw for t in group for kw in t.keywords
        ).lower()
        for kw in self.EGYPT_KEYWORDS:
            if kw.lower() in all_kw_text:
                score += 0.2
                break

        # Region-specific sources boost
        for t in group:
            if t.region == "EG":
                score += 0.2
                break

        # Source from Egyptian platforms/feeds
        for t in group:
            if any(
                egyptian_indicator in (t.url or "").lower()
                for egyptian_indicator in ["eg", "egypt", "مصر"]
            ):
                score += 0.1
                break

        # Global trends get moderate baseline if they're popular in Egypt
        if score < 0.3:
            score = 0.3  # Baseline: global trends still matter

        return min(score, 1.0)

    def _estimate_visual_potential(
        self, primary: RawTrendData, keywords: list[str]
    ) -> float:
        """Estimate visual/creative potential of a trend."""
        score = 0.3  # Baseline

        text = f"{primary.title} {primary.description} {' '.join(keywords)}".lower()

        for kw in self.VISUAL_KEYWORDS:
            if kw.lower() in text:
                score += 0.15

        # TikTok source = high visual potential
        if primary.source == TrendSource.TIKTOK:
            score += 0.2
        elif primary.source == TrendSource.YOUTUBE:
            score += 0.15
        elif primary.source == TrendSource.INSTAGRAM:
            score += 0.2

        return min(score, 1.0)

    def _estimate_memeability(
        self, primary: RawTrendData, keywords: list[str]
    ) -> float:
        """Estimate memeability of a trend."""
        score = 0.2  # Baseline

        text = f"{primary.title} {primary.description} {' '.join(keywords)}".lower()

        for kw in self.MEME_KEYWORDS:
            if kw.lower() in text:
                score += 0.15

        # High velocity = memeable
        if primary.velocity and primary.velocity > 50:
            score += 0.15

        # TikTok trends are often memeable
        if primary.source == TrendSource.TIKTOK:
            score += 0.15

        return min(score, 1.0)

    def _estimate_audience_fit(
        self, primary: RawTrendData, sources: list[TrendSource]
    ) -> float:
        """Estimate audience fit for Egypt 18-35 demographic."""
        score = 0.4  # Baseline

        # Social media sources indicate younger audience alignment
        young_sources = {TrendSource.TIKTOK, TrendSource.INSTAGRAM, TrendSource.TWITTER}
        if set(sources) & young_sources:
            score += 0.2

        # Multiple sources = broader appeal
        score += min(len(sources) * 0.1, 0.3)

        return min(score, 1.0)

    def _calculate_confidence(
        self, group: list[RawTrendData], sources: list[TrendSource]
    ) -> float:
        """Calculate confidence score based on data richness."""
        score = 0.3  # Baseline

        # More sources = higher confidence
        score += min(len(sources) * 0.15, 0.4)

        # Rich descriptions
        if any(len(t.description or "") > 50 for t in group):
            score += 0.1

        # Volume data available
        if any(t.volume and t.volume > 0 for t in group):
            score += 0.1

        # Source reliability
        max_reliability = max(
            self.SOURCE_WEIGHTS.get(s, 0.5) for s in sources
        )
        score += max_reliability * 0.1

        return min(score, 1.0)

    def _infer_why_trending(self, group: list[RawTrendData]) -> str:
        """Infer why a topic is trending based on available data."""
        reasons = []

        sources = set(t.source.value for t in group)
        if len(sources) > 1:
            reasons.append(f"Trending across {len(sources)} platforms ({', '.join(sources)})")

        max_volume = max((t.volume for t in group if t.volume), default=0)
        if max_volume > 100000:
            reasons.append(f"High search volume ({max_volume:,.0f}+)")
        elif max_volume > 10000:
            reasons.append(f"Notable search volume ({max_volume:,.0f}+)")

        descriptions = [t.description for t in group if t.description]
        if descriptions:
            reasons.append(descriptions[0][:200])

        return " | ".join(reasons) if reasons else "Trending topic detected"

    def _build_description(self, group: list[RawTrendData]) -> str:
        """Build a composite description from group data."""
        descs = [t.description for t in group if t.description]
        if descs:
            return max(descs, key=len)
        sources = ", ".join(set(t.source.value for t in group))
        return f"Trending topic detected from: {sources}"
