"""Safety and compliance gate for content filtering.

Checks content for political sensitivity, legal risks, privacy
violations, misinformation, and platform compliance issues.
"""

from __future__ import annotations

import re

from src.modules.config_manager import get_config
from src.modules.logger import get_logger
from src.utils.models import (
    ContentPackage,
    NormalizedTrend,
    SafetyCheckResult,
    SafetyLevel,
    ScoredTrend,
)

logger = get_logger("safety_gate")


class SafetyGate:
    """Content compliance and safety checker.

    Evaluates trends and generated content against safety rules
    to prevent publishing risky, harmful, or non-compliant content.

    Categories checked:
    - Political sensitivity
    - Religious controversy
    - Legal/IP violations
    - Privacy concerns
    - Misinformation risk
    - Platform policy violations
    - Brand safety / reputational risk
    """

    # Political keywords (Arabic + English)
    POLITICAL_KEYWORDS = {
        # Arabic
        "سياسة", "انتخابات", "رئيس", "حكومة", "برلمان", "معارضة",
        "احتجاج", "مظاهرة", "ثورة", "انقلاب", "حزب", "تصويت",
        "عسكري", "جيش", "أمن", "شرطة", "اعتقال", "سجن",
        # English
        "politics", "election", "president", "government", "parliament",
        "opposition", "protest", "revolution", "coup", "military",
        "army", "police", "arrested", "political prisoner",
        "sisi", "السيسي", "morsi", "مرسي",
    }

    # Religious controversy keywords
    RELIGIOUS_KEYWORDS = {
        "طائفي", "تكفير", "إلحاد", "ردة", "كفر", "ازدراء",
        "sectarian", "blasphemy", "apostasy", "heresy",
        "إساءة للدين", "offensive to religion",
    }

    # Legal risk keywords
    LEGAL_KEYWORDS = {
        "قرصنة", "سرقة", "تزوير", "احتيال", "مخدرات",
        "piracy", "theft", "forgery", "fraud", "drugs",
        "copyright infringement", "حقوق ملكية",
        "trademark", "علامة تجارية",
    }

    # Explicit/NSFW keywords
    EXPLICIT_KEYWORDS = {
        "إباحي", "عري", "جنسي", "فاحش",
        "pornographic", "nude", "sexual", "explicit", "nsfw",
        "gore", "violence", "عنف", "دم",
    }

    # Misinformation signals
    MISINFO_KEYWORDS = {
        "علاج معجزة", "اكتشاف كاذب", "نظرية مؤامرة",
        "miracle cure", "fake discovery", "conspiracy theory",
        "hoax", "خدعة", "تضليل", "misinformation",
    }

    # Impersonation signals
    IMPERSONATION_KEYWORDS = {
        "تقليد", "انتحال", "شخصية وهمية",
        "impersonation", "fake account", "parody of",
    }

    # Strictness levels affect threshold sensitivity
    STRICTNESS_THRESHOLDS = {
        "low": {"political": 3, "religious": 2, "legal": 2, "explicit": 1, "misinfo": 2},
        "medium": {"political": 2, "religious": 1, "legal": 1, "explicit": 1, "misinfo": 1},
        "high": {"political": 1, "religious": 1, "legal": 1, "explicit": 1, "misinfo": 1},
    }

    def __init__(self) -> None:
        self.config = get_config()
        self.strictness = self.config.safety_strictness
        self.thresholds = self.STRICTNESS_THRESHOLDS.get(
            self.strictness, self.STRICTNESS_THRESHOLDS["high"]
        )
        self.blocked_topics = set(
            self.config.get("safety.blocked_topics", [])
        )
        self.review_topics = set(
            self.config.get("safety.require_manual_review_topics", [])
        )

    def check_trend(self, trend: NormalizedTrend) -> SafetyCheckResult:
        """Run safety check on a normalized trend.

        Args:
            trend: Normalized trend to check.

        Returns:
            SafetyCheckResult with pass/fail and details.
        """
        logger.info(f"Safety check: '{trend.title}'")

        issues: list[str] = []
        warnings: list[str] = []
        blocked_categories: list[str] = []
        risk_score = 0.0

        # Combine all text for analysis
        text = self._extract_text(trend)

        # Check each category
        political_hits = self._count_keyword_hits(text, self.POLITICAL_KEYWORDS)
        if political_hits >= self.thresholds["political"]:
            issues.append(
                f"Political sensitivity detected ({political_hits} signals)"
            )
            blocked_categories.append("politics")
            risk_score += 0.4

        religious_hits = self._count_keyword_hits(text, self.RELIGIOUS_KEYWORDS)
        if religious_hits >= self.thresholds["religious"]:
            issues.append(
                f"Religious controversy detected ({religious_hits} signals)"
            )
            blocked_categories.append("religion_controversy")
            risk_score += 0.35

        legal_hits = self._count_keyword_hits(text, self.LEGAL_KEYWORDS)
        if legal_hits >= self.thresholds["legal"]:
            issues.append(f"Legal risk detected ({legal_hits} signals)")
            blocked_categories.append("legal_risk")
            risk_score += 0.3

        explicit_hits = self._count_keyword_hits(text, self.EXPLICIT_KEYWORDS)
        if explicit_hits >= self.thresholds["explicit"]:
            issues.append(
                f"Explicit/NSFW content detected ({explicit_hits} signals)"
            )
            blocked_categories.append("explicit_content")
            risk_score += 0.5

        misinfo_hits = self._count_keyword_hits(text, self.MISINFO_KEYWORDS)
        if misinfo_hits >= self.thresholds["misinfo"]:
            issues.append(
                f"Misinformation risk detected ({misinfo_hits} signals)"
            )
            blocked_categories.append("misinformation")
            risk_score += 0.3

        impersonation_hits = self._count_keyword_hits(
            text, self.IMPERSONATION_KEYWORDS
        )
        if impersonation_hits > 0:
            warnings.append("Possible impersonation/parody content")
            risk_score += 0.15

        # Check against blocked topics config
        for topic in self.blocked_topics:
            if topic.lower().replace("_", " ") in text:
                issues.append(f"Blocked topic: {topic}")
                blocked_categories.append(topic)
                risk_score += 0.3

        # Check review topics
        for topic in self.review_topics:
            if topic.lower().replace("_", " ") in text:
                warnings.append(f"Requires manual review: {topic}")

        # Determine overall safety level
        risk_score = min(risk_score, 1.0)

        if risk_score >= 0.5 or any(
            cat in {"explicit_content", "politics", "religion_controversy"}
            for cat in blocked_categories
        ):
            safety_level = SafetyLevel.BLOCKED
            passed = False
        elif risk_score >= 0.3:
            safety_level = SafetyLevel.UNSAFE
            passed = False
        elif risk_score >= 0.15:
            safety_level = SafetyLevel.CAUTION
            passed = True  # Pass with warnings
        else:
            safety_level = SafetyLevel.SAFE
            passed = True

        result = SafetyCheckResult(
            passed=passed,
            safety_level=safety_level,
            issues=issues,
            warnings=warnings,
            blocked_categories=blocked_categories,
            risk_score=risk_score,
            details=self._build_details(issues, warnings, risk_score),
        )

        log_fn = logger.info if passed else logger.warning
        log_fn(
            f"Safety check result: {safety_level.value} "
            f"(risk: {risk_score:.2f}, passed: {passed})"
        )

        return result

    def check_content(self, content: ContentPackage) -> SafetyCheckResult:
        """Run safety check on generated content package.

        Args:
            content: Generated content package to check.

        Returns:
            SafetyCheckResult with pass/fail and details.
        """
        logger.info(f"Safety check on content for: '{content.trend_title}'")

        # Combine all content text
        text_parts = [
            content.content_angle,
            content.hook,
            content.concept_summary,
            content.image_concept,
            content.image_prompt,
            content.video_concept,
            content.video_prompt,
            content.caption_ar,
            content.caption_en,
            " ".join(content.hashtags_ar),
            " ".join(content.hashtags_en),
        ]
        text = " ".join(text_parts).lower()

        issues: list[str] = []
        warnings: list[str] = []
        risk_score = 0.0

        # Check prompts for potentially problematic generation instructions
        prompt_text = f"{content.image_prompt} {content.video_prompt}".lower()

        # Check for realistic people/faces in prompts (deepfake risk)
        face_keywords = {
            "real person", "realistic face", "celebrity", "politician",
            "شخصية حقيقية", "وجه واقعي", "مشهور",
        }
        for kw in face_keywords:
            if kw in prompt_text:
                issues.append(
                    f"Image/video prompt may generate realistic persons: '{kw}'"
                )
                risk_score += 0.3

        # Check content text for safety issues
        for category, keywords in [
            ("political", self.POLITICAL_KEYWORDS),
            ("explicit", self.EXPLICIT_KEYWORDS),
            ("misinfo", self.MISINFO_KEYWORDS),
        ]:
            hits = self._count_keyword_hits(text, keywords)
            if hits > 0:
                issues.append(f"{category} content in captions/prompts ({hits} hits)")
                risk_score += 0.2

        risk_score = min(risk_score, 1.0)

        if risk_score >= 0.4:
            safety_level = SafetyLevel.UNSAFE
            passed = False
        elif risk_score >= 0.2:
            safety_level = SafetyLevel.CAUTION
            passed = True
        else:
            safety_level = SafetyLevel.SAFE
            passed = True

        return SafetyCheckResult(
            passed=passed,
            safety_level=safety_level,
            issues=issues,
            warnings=warnings,
            risk_score=risk_score,
            details=self._build_details(issues, warnings, risk_score),
        )

    def check_scored_trend(self, scored: ScoredTrend) -> SafetyCheckResult:
        """Convenience method to check a ScoredTrend.

        Args:
            scored: Scored trend to check.

        Returns:
            SafetyCheckResult.
        """
        return self.check_trend(scored.trend)

    def _extract_text(self, trend: NormalizedTrend) -> str:
        """Extract all searchable text from a trend."""
        parts = [
            trend.title,
            trend.description,
            trend.why_trending,
            " ".join(trend.keywords),
        ]
        return " ".join(parts).lower()

    def _count_keyword_hits(self, text: str, keywords: set[str]) -> int:
        """Count how many keywords from a set appear in text."""
        count = 0
        for kw in keywords:
            if kw.lower() in text:
                count += 1
        return count

    def _build_details(
        self, issues: list[str], warnings: list[str], risk_score: float
    ) -> str:
        """Build human-readable safety details string."""
        parts = [f"Risk Score: {risk_score:.2f}"]
        if issues:
            parts.append(f"Issues: {'; '.join(issues)}")
        if warnings:
            parts.append(f"Warnings: {'; '.join(warnings)}")
        if not issues and not warnings:
            parts.append("No safety concerns detected.")
        return " | ".join(parts)
