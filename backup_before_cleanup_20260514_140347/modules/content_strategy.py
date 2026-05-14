"""Content Strategy Engine.

Central strategy layer for:
- niches
- viral templates
- hook formulas
- platform rules
- safety defaults
- experiment metadata

This module does not call paid APIs.
It only produces structured strategy recommendations used by the pipeline.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any, Literal


NicheName = Literal[
    "satisfying_visual_loops",
    "family_safe_comedy",
    "safe_curiosity_facts",
]

TemplateName = Literal[
    "endless_loop",
    "relatable_comedy",
    "before_after",
    "guess_what_happens",
    "three_step_story",
    "safe_curiosity_fact",
]

HookType = Literal[
    "curiosity_gap",
    "pattern_interrupt",
    "relatable",
    "loop_tease",
    "before_after",
    "question",
    "safe_challenge",
]

PlatformName = Literal["tiktok", "instagram_reels", "youtube_shorts"]


@dataclass
class Hook:
    hook_type: HookType
    text_ar: str
    text_en: str
    best_for: list[NicheName]
    risk_level: str = "low"


@dataclass
class ViralTemplate:
    name: TemplateName
    title_ar: str
    description_ar: str
    structure: list[str]
    best_for: list[NicheName]
    recommended_duration_seconds: tuple[int, int]
    loop_friendly: bool


@dataclass
class Niche:
    name: NicheName
    title_ar: str
    description_ar: str
    strengths: list[str]
    risks: list[str]
    default_templates: list[TemplateName]
    default_hook_types: list[HookType]


@dataclass
class PlatformRule:
    platform: PlatformName
    duration_min_seconds: int
    duration_max_seconds: int
    aspect_ratio: str
    caption_style: str
    hashtag_count: int
    preferred_content: list[NicheName]
    notes: list[str]


@dataclass
class StrategyRecommendation:
    niche: NicheName
    template: TemplateName
    hook_type: HookType
    hook_text_ar: str
    platform_rules: dict[str, dict[str, Any]]
    recommended_duration_seconds: int
    content_angle_ar: str
    safety_notes: list[str]
    experiment: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ContentStrategyEngine:
    """Rule-based content strategy engine.

    Designed to be deterministic, cheap, safe, and easy to improve later
    with performance data.
    """

    def __init__(self) -> None:
        self.niches = self._build_niches()
        self.templates = self._build_templates()
        self.hooks = self._build_hooks()
        self.platform_rules = self._build_platform_rules()
        self.default_safety_rules = self._build_default_safety_rules()

    def recommend(
        self,
        trend_title: str,
        trend_keywords: list[str] | None = None,
        target_platforms: list[PlatformName] | None = None,
        preferred_niche: NicheName | None = None,
        previous_performance: dict[str, Any] | None = None,
    ) -> StrategyRecommendation:
        """Return a strategy recommendation for a trend."""

        trend_keywords = trend_keywords or []
        target_platforms = target_platforms or ["tiktok", "instagram_reels", "youtube_shorts"]
        previous_performance = previous_performance or {}

        niche = preferred_niche or self._select_niche(trend_title, trend_keywords)
        template = self._select_template(niche, previous_performance)
        hook = self._select_hook(niche, template)

        platform_rules = {
            platform: asdict(self.platform_rules[platform])
            for platform in target_platforms
            if platform in self.platform_rules
        }

        duration = self._select_duration(template, platform_rules)

        return StrategyRecommendation(
            niche=niche,
            template=template,
            hook_type=hook.hook_type,
            hook_text_ar=hook.text_ar,
            platform_rules=platform_rules,
            recommended_duration_seconds=duration,
            content_angle_ar=self._build_content_angle(trend_title, niche, template),
            safety_notes=self.default_safety_rules,
            experiment=self._build_experiment_payload(
                trend_title=trend_title,
                niche=niche,
                template=template,
                hook=hook,
            ),
        )

    def get_strategy_library(self) -> dict[str, Any]:
        """Return full strategy library for debugging or Telegram display."""
        return {
            "niches": {key: asdict(value) for key, value in self.niches.items()},
            "templates": {key: asdict(value) for key, value in self.templates.items()},
            "hooks": [asdict(hook) for hook in self.hooks],
            "platform_rules": {
                key: asdict(value) for key, value in self.platform_rules.items()
            },
            "default_safety_rules": self.default_safety_rules,
        }

    def _select_niche(
        self,
        trend_title: str,
        trend_keywords: list[str],
    ) -> NicheName:
        text = f"{trend_title} {' '.join(trend_keywords)}".lower()

        comedy_words = [
            "ضحك",
            "مضحك",
            "كوميدي",
            "ابوك",
            "امك",
            "بيت",
            "العيلة",
            "family",
            "funny",
            "comedy",
        ]
        curiosity_words = [
            "science",
            "experiment",
            "fact",
            "why",
            "how",
            "challenge",
            "معلومة",
            "تجربة",
            "ليه",
            "ازاي",
        ]
        satisfying_words = [
            "loop",
            "satisfying",
            "visual",
            "asmr",
            "ترتيب",
            "تحول",
            "قبل وبعد",
            "حركة",
        ]

        if any(word in text for word in comedy_words):
            return "family_safe_comedy"

        if any(word in text for word in curiosity_words):
            return "safe_curiosity_facts"

        if any(word in text for word in satisfying_words):
            return "satisfying_visual_loops"

        return "satisfying_visual_loops"

    def _select_template(
        self,
        niche: NicheName,
        previous_performance: dict[str, Any],
    ) -> TemplateName:
        winners = previous_performance.get("template_winners", {})
        if isinstance(winners, dict):
            ranked = sorted(winners.items(), key=lambda x: x[1], reverse=True)
            for template_name, _score in ranked:
                if template_name in self.templates:
                    template = self.templates[template_name]
                    if niche in template.best_for:
                        return template.name

        default_templates = self.niches[niche].default_templates
        return default_templates[0]

    def _select_hook(self, niche: NicheName, template: TemplateName) -> Hook:
        preferred_hook_types = self.niches[niche].default_hook_types

        for hook_type in preferred_hook_types:
            for hook in self.hooks:
                if hook.hook_type == hook_type and niche in hook.best_for:
                    return hook

        for hook in self.hooks:
            if niche in hook.best_for:
                return hook

        return self.hooks[0]

    def _select_duration(
        self,
        template: TemplateName,
        platform_rules: dict[str, dict[str, Any]],
    ) -> int:
        template_obj = self.templates[template]
        template_min, template_max = template_obj.recommended_duration_seconds

        if not platform_rules:
            return min(max(10, template_min), template_max)

        platform_max = min(rule["duration_max_seconds"] for rule in platform_rules.values())
        platform_min = max(rule["duration_min_seconds"] for rule in platform_rules.values())

        duration = 10
        duration = max(duration, template_min, platform_min)
        duration = min(duration, template_max, platform_max)

        return duration

    def _build_content_angle(
        self,
        trend_title: str,
        niche: NicheName,
        template: TemplateName,
    ) -> str:
        niche_title = self.niches[niche].title_ar
        template_title = self.templates[template].title_ar

        return (
            f"تحويل الترند إلى محتوى قصير آمن ضمن مجال: {niche_title}. "
            f"يستخدم قالب: {template_title}. "
            f"الفكرة مستوحاة من: {trend_title[:120]}"
        )

    def _build_experiment_payload(
        self,
        trend_title: str,
        niche: NicheName,
        template: TemplateName,
        hook: Hook,
    ) -> dict[str, Any]:
        return {
            "experiment_id": datetime.utcnow().strftime("exp_%Y%m%d_%H%M%S"),
            "created_at": datetime.utcnow().isoformat(),
            "hypothesis": (
                f"Hook type '{hook.hook_type}' with template '{template}' "
                f"will improve retention for niche '{niche}'."
            ),
            "trend_title": trend_title,
            "niche": niche,
            "template": template,
            "hook_type": hook.hook_type,
            "variant": "A",
            "changed_variable": "hook",
            "metrics_to_watch": [
                "completion_rate",
                "rewatch_rate",
                "shares",
                "saves",
                "comments",
                "followers_gained",
                "views",
            ],
            "winner": None,
            "result": None,
        }

    def _build_niches(self) -> dict[NicheName, Niche]:
        return {
            "satisfying_visual_loops": Niche(
                name="satisfying_visual_loops",
                title_ar="حلقات بصرية مرضية",
                description_ar=(
                    "محتوى بصري يعتمد على الحركة المتكررة، التحولات، "
                    "والنهايات التي تعود للبداية."
                ),
                strengths=[
                    "مناسب لكل اللغات",
                    "آمن نسبيًا",
                    "قوي في إعادة المشاهدة",
                    "ممتاز للأتمتة",
                ],
                risks=[
                    "قد يصبح مكررًا إذا لم يتم تنويع القوالب",
                    "يحتاج جودة بصرية عالية",
                ],
                default_templates=["endless_loop", "before_after"],
                default_hook_types=["loop_tease", "curiosity_gap"],
            ),
            "family_safe_comedy": Niche(
                name="family_safe_comedy",
                title_ar="كوميديا عائلية آمنة",
                description_ar=(
                    "مواقف يومية بسيطة ومرحة بدون إساءة أو تنمر أو محتوى حساس."
                ),
                strengths=[
                    "قريب من الجمهور المصري والعربي",
                    "قابل للتعليقات والمشاركة",
                    "يناسب الترندات اليومية",
                ],
                risks=[
                    "يجب تجنب التنمر أو السخرية من أشخاص",
                    "يجب تجنب الإيحاءات أو العلاقات",
                ],
                default_templates=["relatable_comedy", "three_step_story"],
                default_hook_types=["relatable", "question"],
            ),
            "safe_curiosity_facts": Niche(
                name="safe_curiosity_facts",
                title_ar="فضول ومعلومات آمنة",
                description_ar=(
                    "محتوى قصير قائم على سؤال أو معلومة غريبة بدون تجارب خطرة "
                    "أو ادعاءات طبية أو مالية."
                ),
                strengths=[
                    "قوي في الحفظ والمشاركة",
                    "مناسب لـ Shorts وReels",
                    "قابل للتوسع في سلاسل",
                ],
                risks=[
                    "يجب منع المعلومات المضللة",
                    "يجب منع التجارب الخطرة",
                    "يحتاج صياغة دقيقة",
                ],
                default_templates=["guess_what_happens", "safe_curiosity_fact"],
                default_hook_types=["curiosity_gap", "question"],
            ),
        }

    def _build_templates(self) -> dict[TemplateName, ViralTemplate]:
        return {
            "endless_loop": ViralTemplate(
                name="endless_loop",
                title_ar="حلقة لا نهائية",
                description_ar="بداية ونهاية متشابهتان تدفعان المشاهد لإعادة الفيديو.",
                structure=[
                    "Hook سريع",
                    "حركة بصرية متكررة",
                    "تحول بسيط",
                    "نهاية تعود لأول لقطة",
                ],
                best_for=["satisfying_visual_loops"],
                recommended_duration_seconds=(7, 15),
                loop_friendly=True,
            ),
            "relatable_comedy": ViralTemplate(
                name="relatable_comedy",
                title_ar="كوميديا موقف يومي",
                description_ar="موقف مألوف يتصاعد بشكل بسيط ثم ينتهي بلقطة مرحة.",
                structure=[
                    "موقف يومي",
                    "مبالغة بسيطة",
                    "لحظة مضحكة",
                    "سؤال للتعليقات",
                ],
                best_for=["family_safe_comedy"],
                recommended_duration_seconds=(8, 20),
                loop_friendly=False,
            ),
            "before_after": ViralTemplate(
                name="before_after",
                title_ar="قبل وبعد",
                description_ar="تحول سريع وواضح من حالة إلى حالة أخرى.",
                structure=[
                    "لقطة قبل",
                    "انتقال سريع",
                    "نتيجة بعد",
                    "إعادة عرض مختصرة",
                ],
                best_for=["satisfying_visual_loops"],
                recommended_duration_seconds=(7, 18),
                loop_friendly=True,
            ),
            "guess_what_happens": ViralTemplate(
                name="guess_what_happens",
                title_ar="خمن ما سيحدث",
                description_ar="سؤال فضولي مع انتظار قصير ثم نتيجة آمنة غير متوقعة.",
                structure=[
                    "سؤال واضح",
                    "انتظار قصير",
                    "نتيجة غير متوقعة",
                    "تعليق قصير",
                ],
                best_for=["safe_curiosity_facts"],
                recommended_duration_seconds=(8, 20),
                loop_friendly=False,
            ),
            "three_step_story": ViralTemplate(
                name="three_step_story",
                title_ar="قصة من ثلاث خطوات",
                description_ar="بداية واضحة، تصعيد بسيط، ونهاية مرضية.",
                structure=[
                    "بداية",
                    "تصعيد",
                    "نهاية",
                ],
                best_for=["family_safe_comedy", "safe_curiosity_facts"],
                recommended_duration_seconds=(10, 25),
                loop_friendly=False,
            ),
            "safe_curiosity_fact": ViralTemplate(
                name="safe_curiosity_fact",
                title_ar="معلومة فضولية آمنة",
                description_ar="معلومة قصيرة مدعومة بصياغة آمنة وبلا ادعاءات حساسة.",
                structure=[
                    "معلومة غريبة",
                    "توضيح بصري",
                    "سؤال أو دعوة للتفاعل",
                ],
                best_for=["safe_curiosity_facts"],
                recommended_duration_seconds=(10, 30),
                loop_friendly=False,
            ),
        }

    def _build_hooks(self) -> list[Hook]:
        return [
            Hook(
                hook_type="curiosity_gap",
                text_ar="مستحيل تتوقع اللي هيحصل...",
                text_en="You will not expect what happens next...",
                best_for=["safe_curiosity_facts", "satisfying_visual_loops"],
            ),
            Hook(
                hook_type="loop_tease",
                text_ar="أبسط حاجة... بس هتتفرج عليها مرتين",
                text_en="So simple... but you may watch it twice",
                best_for=["satisfying_visual_loops"],
            ),
            Hook(
                hook_type="relatable",
                text_ar="ده بيحصل في كل بيت تقريبًا",
                text_en="This happens in almost every home",
                best_for=["family_safe_comedy"],
            ),
            Hook(
                hook_type="before_after",
                text_ar="الفرق بين قبل وبعد في ثانية",
                text_en="The before and after in one second",
                best_for=["satisfying_visual_loops"],
            ),
            Hook(
                hook_type="question",
                text_ar="لو حصلت معاك اكتبلي",
                text_en="If this happened to you, comment below",
                best_for=["family_safe_comedy", "safe_curiosity_facts"],
            ),
            Hook(
                hook_type="pattern_interrupt",
                text_ar="فيه تفصيلة صغيرة محدش واخد باله منها",
                text_en="There is one tiny detail most people miss",
                best_for=["safe_curiosity_facts", "satisfying_visual_loops"],
            ),
            Hook(
                hook_type="safe_challenge",
                text_ar="خمن النتيجة قبل ما تظهر",
                text_en="Guess the result before it appears",
                best_for=["safe_curiosity_facts"],
            ),
        ]

    def _build_platform_rules(self) -> dict[PlatformName, PlatformRule]:
        return {
            "tiktok": PlatformRule(
                platform="tiktok",
                duration_min_seconds=7,
                duration_max_seconds=20,
                aspect_ratio="9:16",
                caption_style="short_direct",
                hashtag_count=4,
                preferred_content=[
                    "satisfying_visual_loops",
                    "family_safe_comedy",
                    "safe_curiosity_facts",
                ],
                notes=[
                    "Hook must appear in first 1-2 seconds.",
                    "Prefer fast payoff and replay value.",
                    "Avoid overloaded captions.",
                ],
            ),
            "instagram_reels": PlatformRule(
                platform="instagram_reels",
                duration_min_seconds=7,
                duration_max_seconds=30,
                aspect_ratio="9:16",
                caption_style="clean_medium",
                hashtag_count=6,
                preferred_content=[
                    "satisfying_visual_loops",
                    "family_safe_comedy",
                ],
                notes=[
                    "Clean visuals perform well.",
                    "Use readable text overlays.",
                    "Avoid clutter.",
                ],
            ),
            "youtube_shorts": PlatformRule(
                platform="youtube_shorts",
                duration_min_seconds=15,
                duration_max_seconds=45,
                aspect_ratio="9:16",
                caption_style="short_clear",
                hashtag_count=3,
                preferred_content=[
                    "safe_curiosity_facts",
                    "satisfying_visual_loops",
                    "family_safe_comedy",
                ],
                notes=[
                    "Clear payoff matters.",
                    "Title and first frame are important.",
                    "Series format helps long-term growth.",
                ],
            ),
        }

    def _build_default_safety_rules(self) -> list[str]:
        return [
            "لا للتجارب الخطرة أو المضللة.",
            "لا للادعاءات الطبية.",
            "لا للنصائح المالية.",
            "لا للمحتوى السياسي أو التحريضي.",
            "لا للمحتوى الجنسي أو الإيحائي.",
            "لا لاستخدام المشاهير أو العلامات التجارية.",
            "لا لاستهداف الأطفال مباشرة.",
            "لا للجدل الديني.",
            "لا للتنمر أو السخرية من أشخاص حقيقيين.",
            "لا للمعلومات المضللة.",
            "يفضل استخدام مشاهد مجردة وآمنة وعائلية.",
        ]
    def build_strategy(
        self,
        trend_title: str,
        trend_keywords: list[str] | None = None,
        target_platforms: list[PlatformName] | None = None,
        preferred_niche: NicheName | None = None,
        previous_performance: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        recommendation = self.recommend(
            trend_title=trend_title,
            trend_keywords=trend_keywords,
            target_platforms=target_platforms,
            preferred_niche=preferred_niche,
            previous_performance=previous_performance,
        )

        return recommendation.to_dict()

