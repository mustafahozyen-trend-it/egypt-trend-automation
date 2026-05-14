"""Multi-factor trend scoring engine.

Applies weighted scoring across multiple dimensions to rank
trends by their suitability for content creation.
"""

from __future__ import annotations

from src.modules.config_manager import get_config
from src.modules.logger import get_logger
from src.utils.models import NormalizedTrend, ScoredTrend, TrendScore

logger = get_logger("trend_scoring")


class TrendScorer:
    """Scores trends using weighted multi-factor analysis.

    Scoring dimensions:
    - Virality potential (volume, velocity, multi-platform)
    - Egypt relevance (geographic, cultural, linguistic)
    - Visual potential (imagery, video-friendliness)
    - Safety (risk assessment, compliance)
    - Memeability (shareability, remix potential)
    - Audience fit (demographic alignment)

    Each dimension is scored 0-1, then weighted per config.
    """

    def __init__(self) -> None:
        self.config = get_config()
        self.weights = self.config.scoring_weights
        self.min_score = self.config.get("scoring.minimum_score", 0.4)
        self.safety_threshold = self.config.get("scoring.safety_threshold", 0.7)

    def score_trends(
        self, trends: list[NormalizedTrend]
    ) -> list[ScoredTrend]:
        """Score and rank all normalized trends.

        Args:
            trends: List of normalized trends to score.

        Returns:
            List of scored trends, sorted by weighted total (descending).
        """
        logger.info(f"Scoring {len(trends)} trends...")

        scored: list[ScoredTrend] = []
        for trend in trends:
            score = self._score_single(trend)
            scored.append(ScoredTrend(trend=trend, score=score))

        # Sort by weighted total (descending)
        scored.sort(key=lambda s: s.score.weighted_total, reverse=True)

        # Assign ranks
        for i, item in enumerate(scored):
            item.rank = i + 1

        # Mark those below minimum score
        for item in scored:
            if item.score.weighted_total < self.min_score:
                item.rejection_reason = (
                    f"Score {item.score.weighted_total:.3f} below minimum "
                    f"threshold {self.min_score}"
                )

        logger.info(
            f"Scoring complete. Top score: "
            f"{scored[0].score.weighted_total:.3f} "
            f"({scored[0].trend.title})" if scored else "No trends to score"
        )
        return scored

    def _score_single(self, trend: NormalizedTrend) -> TrendScore:
        """Calculate detailed score for a single trend.

        Args:
            trend: Normalized trend to score.

        Returns:
            TrendScore with breakdown and weighted total.
        """
        penalties: list[str] = []
        bonuses: list[str] = []

        # --- Virality Score ---
        virality = self._score_virality(trend, bonuses)

        # --- Egypt Relevance Score ---
        egypt_relevance = self._score_egypt_relevance(trend, bonuses, penalties)

        # --- Visual Potential Score ---
        visual = self._score_visual_potential(trend, bonuses)

        # --- Safety Score ---
        safety = self._score_safety(trend, penalties)

        # --- Memeability Score ---
        memeability = self._score_memeability(trend, bonuses)

        # --- Audience Fit Score ---
        audience_fit = self._score_audience_fit(trend, bonuses)

        # --- Calculate weighted total ---
        weighted_total = (
            virality * self.weights.get("virality", 0.25)
            + egypt_relevance * self.weights.get("egypt_relevance", 0.25)
            + visual * self.weights.get("visual_potential", 0.15)
            + safety * self.weights.get("safety", 0.15)
            + memeability * self.weights.get("memeability", 0.10)
            + audience_fit * self.weights.get("audience_fit", 0.10)
        )

        # Apply confidence modifier
        confidence_mod = 0.8 + (trend.confidence_score * 0.2)
        weighted_total *= confidence_mod

        return TrendScore(
            trend_id=trend.id,
            virality_score=round(virality, 4),
            egypt_relevance_score=round(egypt_relevance, 4),
            visual_potential_score=round(visual, 4),
            safety_score=round(safety, 4),
            memeability_score=round(memeability, 4),
            audience_fit_score=round(audience_fit, 4),
            weighted_total=round(weighted_total, 4),
            penalties=penalties,
            bonuses=bonuses,
        )

    def _score_virality(
        self, trend: NormalizedTrend, bonuses: list[str]
    ) -> float:
        """Score virality potential (0-1)."""
        score = trend.virality_potential

        # Multi-source bonus
        if len(trend.sources) >= 3:
            score = min(score + 0.15, 1.0)
            bonuses.append(f"Multi-platform presence ({len(trend.sources)} sources)")
        elif len(trend.sources) >= 2:
            score = min(score + 0.08, 1.0)
            bonuses.append(f"Dual-platform presence")

        # High velocity bonus
        if trend.normalized_velocity > 0.7:
            score = min(score + 0.1, 1.0)
            bonuses.append("High velocity (rapidly growing)")

        return min(max(score, 0.0), 1.0)

    def _score_egypt_relevance(
        self, trend: NormalizedTrend, bonuses: list[str], penalties: list[str]
    ) -> float:
        """Score Egypt relevance (0-1)."""
        # Parse from the string score set during normalization
        try:
            score_str = trend.egypt_relevance.replace("Score: ", "")
            score = float(score_str)
        except (ValueError, AttributeError):
            score = 0.4

        # Arabic content bonus
        if trend.language == "ar":
            score = min(score + 0.1, 1.0)
            bonuses.append("Arabic language content")

        # Region-specific data
        if trend.region == "EG":
            score = min(score + 0.05, 1.0)

        if score < 0.3:
            penalties.append("Low Egypt relevance")

        return min(max(score, 0.0), 1.0)

    def _score_visual_potential(
        self, trend: NormalizedTrend, bonuses: list[str]
    ) -> float:
        """Score visual/creative potential (0-1)."""
        score = trend.visual_potential

        if score > 0.7:
            bonuses.append("High visual storytelling potential")

        return min(max(score, 0.0), 1.0)

    def _score_safety(
        self, trend: NormalizedTrend, penalties: list[str]
    ) -> float:
        """Score safety (0-1, where 1 = safest).

        Inverts risk scores: high risk = low safety score.
        """
        # Start safe, subtract for risks
        score = 1.0

        # Safety risk (0-1 scale, higher = riskier)
        score -= trend.safety_risk * 0.4

        # Legal/IP risk
        score -= trend.legal_ip_risk * 0.3

        # Brand risk
        score -= trend.brand_risk * 0.3

        if score < self.safety_threshold:
            penalties.append(
                f"Safety concerns (score: {score:.2f}, "
                f"threshold: {self.safety_threshold})"
            )

        return min(max(score, 0.0), 1.0)

    def _score_memeability(
        self, trend: NormalizedTrend, bonuses: list[str]
    ) -> float:
        """Score memeability (0-1)."""
        score = trend.memeability

        if score > 0.6:
            bonuses.append("High memeability / shareability")

        return min(max(score, 0.0), 1.0)

    def _score_audience_fit(
        self, trend: NormalizedTrend, bonuses: list[str]
    ) -> float:
        """Score audience fit for target demographic (0-1)."""
        score = trend.audience_fit

        if score > 0.7:
            bonuses.append("Strong audience demographic fit")

        return min(max(score, 0.0), 1.0)
