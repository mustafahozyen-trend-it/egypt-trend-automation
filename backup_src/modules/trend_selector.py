"""Trend selector module.

Picks the best trend from scored candidates, applying safety
filters and producing ranked top-10 + final selection.
"""

from __future__ import annotations

from typing import Optional

from src.modules.config_manager import get_config
from src.modules.logger import get_logger
from src.utils.models import ScoredTrend

logger = get_logger("trend_selector")


class TrendSelector:
    """Selects the optimal trend for content generation.

    Selection criteria:
    1. Must pass minimum score threshold
    2. Must pass safety threshold
    3. Must have sufficient visual potential
    4. Must have adequate confidence score
    5. Highest weighted_total wins

    Additional safety filtering:
    - Exclude explicit sexual content
    - Exclude dangerous / harmful challenge content
    - Exclude clearly risky or unsafe material
    """

    BLOCKED_KEYWORDS = [
        # explicit / sexual
        "porn",
        "sex",
        "sexy",
        "xxx",
        "adult",
        "nude",
        "nudity",
        "fetish",
        "OnlyFans",
        "اباحي",
        "إباحي",
        "جنس",
        "عاري",
        "عري",
        "للبالغين",

        # dangerous / harmful
        "suicide",
        "self harm",
        "self-harm",
        "cutting",
        "drugs",
        "meth",
        "cocaine",
        "weapon",
        "gun",
        "knife attack",
        "bomb",
        "terror",
        "dangerous challenge",
        "fire challenge",
        "choking challenge",
        "blackout challenge",
        "poison",
        "قتل",
        "انتحار",
        "مخدرات",
        "سلاح",
        "قنبلة",
        "ارهاب",
        "إرهاب",
        "تحدي خطير",
        "خنق",
        "سم",
    ]

    def __init__(self) -> None:
        self.config = get_config()
        self.min_score = self.config.get("scoring.minimum_score", 0.4)
        self.safety_threshold = self.config.get("scoring.safety_threshold", 0.7)
        self.min_visual = 0.3
        self.min_confidence = 0.3

    def select(
        self, scored_trends: list[ScoredTrend]
    ) -> tuple[Optional[ScoredTrend], list[ScoredTrend]]:
        """Select the best trend and return top-10 ranked list.

        Args:
            scored_trends: List of scored trends (pre-sorted by score).

        Returns:
            Tuple of (selected_trend, top_10_list).
            selected_trend is None if no trend passes all filters.
        """
        logger.info(f"Selecting from {len(scored_trends)} scored trends...")

        if not scored_trends:
            logger.warning("No trends to select from")
            return None, []

        eligible: list[ScoredTrend] = []
        for trend in scored_trends:
            rejection = self._check_eligibility(trend)
            if rejection:
                trend.rejection_reason = rejection
                logger.debug(
                    f"Rejected '{trend.trend.title}': {rejection}"
                )
            else:
                eligible.append(trend)

        top_10 = scored_trends[:10]

        if not eligible:
            logger.warning(
                "No trends passed all filters. "
                "All candidates were rejected."
            )
            self._log_rejection_summary(scored_trends[:10])
            return None, top_10

        selected = eligible[0]
        selected.selected = True

        logger.info(
            f"Selected trend: '{selected.trend.title}' "
            f"(score: {selected.score.weighted_total:.3f}, "
            f"rank: {selected.rank})"
        )

        self._log_selection_rationale(selected, eligible)

        return selected, top_10

    def _check_eligibility(self, trend: ScoredTrend) -> Optional[str]:
        """Check if a trend passes all eligibility criteria."""
        if trend.score.weighted_total < self.min_score:
            return (
                f"Below minimum score ({trend.score.weighted_total:.3f} "
                f"< {self.min_score})"
            )

        if trend.score.safety_score < self.safety_threshold:
            return (
                f"Below safety threshold ({trend.score.safety_score:.3f} "
                f"< {self.safety_threshold})"
            )

        if trend.score.visual_potential_score < self.min_visual:
            return (
                f"Insufficient visual potential "
                f"({trend.score.visual_potential_score:.3f} < {self.min_visual})"
            )

        if trend.trend.confidence_score < self.min_confidence:
            return (
                f"Low confidence ({trend.trend.confidence_score:.3f} "
                f"< {self.min_confidence})"
            )

        text = self._build_search_text(trend)

        if self._contains_blocked_content(text):
            return "Blocked unsafe / explicit content"

        if trend.rejection_reason:
            return trend.rejection_reason

        return None

    def _build_search_text(self, trend: ScoredTrend) -> str:
        title = trend.trend.title or ""
        description = trend.trend.description or ""
        why_trending = trend.trend.why_trending or ""
        keywords = " ".join(trend.trend.keywords or [])
        return f"{title} {description} {why_trending} {keywords}".lower()

    def _contains_blocked_content(self, text: str) -> bool:
        return any(keyword.lower() in text for keyword in self.BLOCKED_KEYWORDS)

    def _log_selection_rationale(
        self, selected: ScoredTrend, eligible: list[ScoredTrend]
    ) -> None:
        """Log why the selected trend was chosen."""
        logger.info("--- Selection Rationale ---")
        logger.info(f"  Title: {selected.trend.title}")
        logger.info(f"  Overall Score: {selected.score.weighted_total:.3f}")
        logger.info(f"  Virality: {selected.score.virality_score:.3f}")
        logger.info(f"  Egypt Relevance: {selected.score.egypt_relevance_score:.3f}")
        logger.info(f"  Visual Potential: {selected.score.visual_potential_score:.3f}")
        logger.info(f"  Safety: {selected.score.safety_score:.3f}")
        logger.info(f"  Memeability: {selected.score.memeability_score:.3f}")
        logger.info(f"  Audience Fit: {selected.score.audience_fit_score:.3f}")
        logger.info(f"  Sources: {[s.value for s in selected.trend.sources]}")
        if selected.score.bonuses:
            logger.info(f"  Bonuses: {selected.score.bonuses}")
        logger.info(f"  Eligible alternatives: {len(eligible) - 1}")

    def _log_rejection_summary(self, trends: list[ScoredTrend]) -> None:
        """Log summary of why all trends were rejected."""
        logger.warning("--- All Trends Rejected ---")
        for t in trends[:5]:
            logger.warning(
                f"  '{t.trend.title}': "
                f"score={t.score.weighted_total:.3f}, "
                f"reason={t.rejection_reason or 'unknown'}"
            )


def format_trend_report(
    selected: Optional[ScoredTrend],
    top_10: list[ScoredTrend],
) -> str:
    """Format a human-readable trend report.

    Args:
        selected: The selected trend (or None).
        top_10: Top 10 scored trends.

    Returns:
        Formatted report string.
    """
    lines = []
    lines.append("=" * 50)
    lines.append("EGYPT TREND INTELLIGENCE REPORT")
    lines.append("=" * 50)
    lines.append("")

    if selected:
        lines.append("SELECTED TREND:")
        lines.append(f"  Title: {selected.trend.title}")
        lines.append(f"  Score: {selected.score.weighted_total:.3f}")
        lines.append(f"  Why: {selected.trend.why_trending}")
        lines.append(f"  Sources: {[s.value for s in selected.trend.sources]}")
        lines.append("")
    else:
        lines.append("NO TREND SELECTED")
        lines.append("All candidates were rejected by safety/quality filters.")
        lines.append("")

    lines.append("TOP 10 TRENDS:")
    lines.append("-" * 40)
    for i, t in enumerate(top_10, 1):
        status = "SELECTED" if t.selected else (
            f"REJECTED: {t.rejection_reason}" if t.rejection_reason else "eligible"
        )
        lines.append(
            f"  {i}. [{t.score.weighted_total:.3f}] {t.trend.title} "
            f"({status})"
        )

    lines.append("")
    lines.append("=" * 50)
    return "\n".join(lines)