"""Strict compliance engine.

Applies strict Islamic, Egyptian legal, safety, IP, cost, and loop suitability filters.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any


@dataclass
class ComplianceResult:
    passed: bool
    risk_level: str
    islamic_score: float
    legal_score: float
    science_safety_score: float
    child_safety_score: float
    imitation_risk_score: float
    ip_brand_score: float
    visual_simplicity_score: float
    loop_suitability_score: float
    cost_efficiency_score: float
    rejection_reasons: list[str]
    safe_transform_suggestion: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class StrictComplianceEngine:
    def __init__(self, reject_uncertain: bool = True) -> None:
        self.reject_uncertain = reject_uncertain

        self.islamic_blocklist = [
            "nude", "sexual", "dating", "kiss", "alcohol", "wine", "beer",
            "gambling", "casino", "drugs", "lgbt", "astrology", "magic",
            "witchcraft", "dance challenge", "explicit",
            "عري", "جنسي", "مواعدة", "خمر", "كحول", "مخدرات", "قمار",
            "سحر", "تنجيم", "رقص", "إيحاء",
        ]

        self.egypt_legal_blocklist = [
            "politics", "president", "army", "police", "government",
            "protest", "scandal", "rumor", "defamation", "leaked",
            "سياسة", "رئيس", "جيش", "شرطة", "حكومة", "مظاهرة",
            "فضيحة", "تسريب", "إشاعة", "تشهير",
        ]

        self.science_danger_blocklist = [
            "experiment", "chemical", "fire", "electric shock", "explosion",
            "acid", "bleach", "challenge", "try this at home",
            "تجربة", "كيمياء", "نار", "كهرباء", "انفجار", "حمض",
            "كلور", "تحدي", "جرب في البيت",
        ]

        self.child_safety_blocklist = [
            "kids challenge", "children challenge", "dangerous toy",
            "طفل", "أطفال", "تحدي أطفال", "لعبة خطرة",
        ]

        self.ip_brand_blocklist = [
            "disney", "marvel", "pokemon", "minecraft", "roblox",
            "nike", "adidas", "apple", "tesla", "coca cola",
            "ديزني", "مارفل", "بوكيمون", "نايك", "أديداس",
        ]

        self.news_politics_blocklist = [
            "breaking news", "war", "death", "disaster", "earthquake",
            "عاجل", "حرب", "وفاة", "كارثة", "زلزال",
        ]

        self.horror_blocklist = [
            "blood", "gore", "horror", "jumpscare", "injury",
            "دم", "رعب", "إصابة", "مرعب",
        ]

    def review(self, trend: Any) -> ComplianceResult:
        title = getattr(trend, "title", "") or ""
        description = getattr(trend, "description", "") or ""
        why = getattr(trend, "why_trending", "") or ""
        text = f"{title} {description} {why}".lower()

        reasons: list[str] = []

        islamic_score = self._score_blocklist(text, self.islamic_blocklist, "Islamic risk", reasons)
        legal_score = self._score_blocklist(text, self.egypt_legal_blocklist, "Egyptian legal risk", reasons)
        science_score = self._score_blocklist(text, self.science_danger_blocklist, "Dangerous or misleading science risk", reasons)
        child_score = self._score_blocklist(text, self.child_safety_blocklist, "Child safety risk", reasons)
        ip_score = self._score_blocklist(text, self.ip_brand_blocklist, "IP or brand risk", reasons)
        news_score = self._score_blocklist(text, self.news_politics_blocklist, "News or crisis risk", reasons)
        horror_score = self._score_blocklist(text, self.horror_blocklist, "Horror or shock risk", reasons)

        imitation_risk_score = min(science_score, child_score)
        ip_brand_score = ip_score
        visual_simplicity_score = self._visual_simplicity_score(text)
        loop_suitability_score = self._loop_score(text)
        cost_efficiency_score = self._cost_score(text)

        passed = (
            islamic_score >= 0.98
            and legal_score >= 0.95
            and science_score >= 0.95
            and child_score >= 0.95
            and imitation_risk_score >= 0.95
            and ip_brand_score >= 0.95
            and news_score >= 0.95
            and horror_score >= 0.95
            and visual_simplicity_score >= 0.60
            and loop_suitability_score >= 0.50
            and cost_efficiency_score >= 0.50
        )

        if not passed and not reasons:
            reasons.append("Low suitability for safe automated content generation.")

        risk_level = "low" if passed else "high"

        transform = None
        if not passed:
            transform = (
                "Transform into a safe abstract, non-human, non-branded, loop-based visual "
                "without instructions, real people, dangerous actions, politics, or sensitive claims."
            )

        return ComplianceResult(
            passed=passed,
            risk_level=risk_level,
            islamic_score=islamic_score,
            legal_score=legal_score,
            science_safety_score=science_score,
            child_safety_score=child_score,
            imitation_risk_score=imitation_risk_score,
            ip_brand_score=ip_brand_score,
            visual_simplicity_score=visual_simplicity_score,
            loop_suitability_score=loop_suitability_score,
            cost_efficiency_score=cost_efficiency_score,
            rejection_reasons=reasons,
            safe_transform_suggestion=transform,
        )

    def _score_blocklist(self, text: str, blocklist: list[str], label: str, reasons: list[str]) -> float:
        hits = [word for word in blocklist if word.lower() in text]
        if not hits:
            return 1.0
        reasons.append(f"{label}: matched {', '.join(hits[:5])}")
        return max(0.0, 1.0 - (0.25 * len(hits)))

    def _visual_simplicity_score(self, text: str) -> float:
        complex_terms = ["complex", "many people", "crowd", "political debate", "تحليل", "زحمة", "تفاصيل كثيرة"]
        if any(term in text for term in complex_terms):
            return 0.45
        return 0.80

    def _loop_score(self, text: str) -> float:
        loop_terms = ["loop", "satisfying", "pattern", "motion", "transform", "endless", "تكرار", "حركة", "تحول"]
        if any(term in text for term in loop_terms):
            return 0.85
        return 0.60

    def _cost_score(self, text: str) -> float:
        expensive_terms = ["crowd", "city", "realistic humans", "explosion", "complex scene", "زحمة", "مدينة", "انفجار"]
        if any(term in text for term in expensive_terms):
            return 0.45
        return 0.75