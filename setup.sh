#!/usr/bin/env bash
set -e

mkdir -p src/modules
mkdir -p src/utils
mkdir -p artifacts/runs
mkdir -p artifacts/media/images
mkdir -p artifacts/media/videos
mkdir -p artifacts/media/previews
mkdir -p artifacts/performance
mkdir -p artifacts/decisions
mkdir -p logs

touch src/__init__.py
touch src/modules/__init__.py
touch src/utils/__init__.py

cat > src/modules/hook_patterns.py <<'EOF'
from __future__ import annotations


class HookPatterns:
    def all_patterns(self) -> list[dict]:
        return [
            {"type": "curiosity", "template": "استنى... {question}", "strength": 9},
            {"type": "surprise", "template": "مستحيل تتوقع اللي هيحصل دلوقتي", "strength": 8.5},
            {"type": "visual", "template": "ركز في التفصيلة دي", "strength": 8},
            {"type": "challenge", "template": "خمن النتيجة قبل ما تظهر", "strength": 8.2},
            {"type": "loop", "template": "هتعيد اللقطة دي مرتين", "strength": 8.8},
            {"type": "exaggeration", "template": "الحاجة دي كبرت زيادة عن اللزوم", "strength": 9},
            {"type": "unexpected_behavior", "template": "هو ليه عمل كده فجأة؟", "strength": 9.2},
        ]
EOF

cat > src/modules/hook_scorer.py <<'EOF'
from __future__ import annotations

from typing import Any


class HookScorer:
    def score(
        self,
        *,
        hook: dict[str, Any],
        idea: dict[str, Any],
        fusion: dict[str, Any] | None = None,
    ) -> float:
        fusion = fusion or {}

        score = float(hook.get("strength", 5))
        text = str(hook.get("text", ""))
        hook_type = str(hook.get("type", ""))

        trigger = str(idea.get("primary_trigger", idea.get("human_trigger", ""))).lower()
        visual_score = float(fusion.get("visual_score", 0) or 0)
        retention_score = float(fusion.get("retention_score", 0) or 0)
        over_score = float(fusion.get("over_exaggeration_score", 0) or 0)
        unexpected_score = float(fusion.get("unexpected_behavior_score", 0) or 0)

        if hook_type in trigger:
            score += 0.8

        if hook_type in {"curiosity", "surprise", "loop"}:
            score += 0.7

        if hook_type == "exaggeration" and over_score >= 7:
            score += 1.0

        if hook_type == "unexpected_behavior" and unexpected_score >= 7:
            score += 1.0

        if visual_score >= 7:
            score += 0.4

        if retention_score >= 7:
            score += 0.4

        word_count = len(text.split())
        if word_count <= 8:
            score += 0.5
        elif word_count > 12:
            score -= 0.8

        if "استنى" in text or "ركز" in text or "خمن" in text or "ليه" in text:
            score += 0.5

        return min(round(score, 2), 10.0)
EOF

cat > src/modules/hook_engine.py <<'EOF'
from __future__ import annotations

from typing import Any

from src.modules.hook_patterns import HookPatterns
from src.modules.hook_scorer import HookScorer
from src.modules.logger import get_logger

logger = get_logger("hook_engine")


class HookEngine:
    def __init__(self, min_score: float = 7.0) -> None:
        self.patterns = HookPatterns()
        self.scorer = HookScorer()
        self.min_score = min_score

    def generate(
        self,
        *,
        idea: dict[str, Any],
        fusion: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        fusion = fusion or {}

        question = str(fusion.get("open_loop_question") or "فيه حاجة غريبة هتحصل")
        idea_title = str(idea.get("idea_title", ""))

        hooks: list[dict[str, Any]] = []

        for pattern in self.patterns.all_patterns():
            text = pattern["template"].format(
                question=question,
                idea=idea_title,
            )

            hook = {
                "type": pattern["type"],
                "text": text,
                "strength": pattern["strength"],
                "length_words": len(text.split()),
            }

            hook["score"] = self.scorer.score(
                hook=hook,
                idea=idea,
                fusion=fusion,
            )
            hook["decision"] = "approve" if hook["score"] >= self.min_score else "weak"

            hooks.append(hook)

        hooks.sort(key=lambda item: item["score"], reverse=True)

        result = {
            "idea_title": idea_title,
            "hooks": hooks,
            "best_hook": hooks[0] if hooks else {},
            "top_3": hooks[:3],
            "decision": "approve" if hooks and hooks[0]["score"] >= self.min_score else "needs_work",
        }

        logger.info(
            f"HookEngine: decision={result['decision']} "
            f"best_score={result['best_hook'].get('score')}"
        )

        return result
EOF

cat > src/modules/visual_logic_engine.py <<'EOF'
from __future__ import annotations

from typing import Any


class VisualLogicEngine:
    def analyze(self, idea: dict[str, Any], fusion: dict[str, Any] | None = None) -> dict[str, Any]:
        fusion = fusion or {}

        first_frame = (
            fusion.get("visual_hook")
            or idea.get("one_image_scene")
            or idea.get("visual_core")
            or "عنصر واضح في منتصف الكادر"
        )

        return {
            "first_frame": first_frame,
            "main_subject": self._main_subject(first_frame),
            "visual_question": fusion.get("open_loop_question") or "إيه اللي هيحصل؟",
            "motion": self._motion_type(first_frame),
            "scale_rule": "use obvious scale contrast and over-exaggeration",
            "unexpected_rule": "subject must behave in a surprising but safe way",
            "loop_rule": fusion.get("loop_design") or "last frame returns to first frame",
        }

    def _main_subject(self, text: str) -> str:
        if "قط" in text or "cat" in text.lower():
            return "cat"
        if "فشار" in text or "popcorn" in text.lower():
            return "popcorn"
        return "main visual subject"

    def _motion_type(self, text: str) -> str:
        lowered = text.lower()

        if "يطير" in lowered or "fly" in lowered:
            return "flying"
        if "ينهار" in lowered or "collapse" in lowered:
            return "collapse"
        if "يتحول" in lowered or "transform" in lowered:
            return "transformation"
        if "يفيض" in lowered or "overflow" in lowered:
            return "overflow"

        return "implied_motion"
EOF

cat > src/modules/scene_builder.py <<'EOF'
from __future__ import annotations

from typing import Any

from src.modules.logger import get_logger
from src.modules.visual_logic_engine import VisualLogicEngine

logger = get_logger("scene_builder")


class SceneBuilder:
    def __init__(self) -> None:
        self.visual_logic = VisualLogicEngine()

    def build(
        self,
        *,
        idea: dict[str, Any],
        hook_result: dict[str, Any],
        fusion: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        fusion = fusion or {}
        visual = self.visual_logic.analyze(idea, fusion)

        best_hook = hook_result.get("best_hook", {}) or {}
        hook_text = best_hook.get("text") or "استنى وشوف اللي هيحصل"

        scenes = [
            {
                "time": "0-3s",
                "role": "hook",
                "visual": visual["first_frame"],
                "text_overlay": hook_text,
                "camera": "tight vertical shot, clear main subject",
            },
            {
                "time": "3-8s",
                "role": "setup",
                "visual": f"{visual['main_subject']} starts a simple action",
                "text_overlay": "كل حاجة شكلها عادي...",
                "camera": "slow push-in",
            },
            {
                "time": "8-15s",
                "role": "build",
                "visual": "the result becomes exaggerated and visually bigger than expected",
                "text_overlay": "بس الموضوع بدأ يكبر",
                "camera": "increase motion and scale contrast",
            },
            {
                "time": "15-23s",
                "role": "twist",
                "visual": "unexpected safe behavior creates a funny surprise",
                "text_overlay": "إيه اللي حصل ده؟",
                "camera": "fast reveal cut",
            },
            {
                "time": "23-30s",
                "role": "loop",
                "visual": visual["loop_rule"],
                "text_overlay": "عيدها تاني",
                "camera": "match cut to first frame",
            },
        ]

        result = {
            "title": idea.get("idea_title", ""),
            "hook_text": hook_text,
            "visual_logic": visual,
            "scenes": scenes,
            "duration_seconds": 30,
            "structure": "hook_setup_build_twist_loop",
            "decision": "approve",
        }

        logger.info("SceneBuilder: scene plan generated")
        return result
EOF

cat > src/modules/fusion_upgrade.py <<'EOF'
from __future__ import annotations

from typing import Any

from src.modules.logger import get_logger

logger = get_logger("fusion_upgrade")


class FusionUpgrade:
    def upgrade(
        self,
        *,
        fusion: dict[str, Any],
        hook_result: dict[str, Any] | None = None,
        scene_plan: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        hook_result = hook_result or {}
        scene_plan = scene_plan or {}

        visual_score = float(fusion.get("visual_score", 0) or 0)
        retention_score = float(fusion.get("retention_score", 0) or 0)
        over_score = float(fusion.get("over_exaggeration_score", 0) or 0)
        unexpected_score = float(fusion.get("unexpected_behavior_score", 0) or 0)
        hook_score = float((hook_result.get("best_hook", {}) or {}).get("score", 0) or 0)

        scene_score = self._score_scene(scene_plan)

        upgraded_score = (
            visual_score * 0.20
            + retention_score * 0.20
            + over_score * 0.15
            + unexpected_score * 0.15
            + hook_score * 0.15
            + scene_score * 0.15
        )

        weak_points = []
        if over_score < 7:
            weak_points.append("low_over_exaggeration")
        if unexpected_score < 7:
            weak_points.append("low_unexpected_behavior")
        if hook_score < 7:
            weak_points.append("weak_hook")
        if scene_score < 7:
            weak_points.append("weak_scene_structure")

        result = {
            "original_fusion_score": fusion.get("fusion_score", 0),
            "upgraded_fusion_score": round(upgraded_score, 2),
            "scene_score": scene_score,
            "hook_score": hook_score,
            "weak_points": weak_points,
            "decision": "approve" if upgraded_score >= 7 and not weak_points else "needs_improvement",
            "recommendations": self._recommendations(weak_points),
        }

        logger.info(
            f"FusionUpgrade: decision={result['decision']} "
            f"score={result['upgraded_fusion_score']}"
        )

        return result

    def _score_scene(self, scene_plan: dict[str, Any]) -> float:
        scenes = scene_plan.get("scenes", []) or []
        roles = {scene.get("role") for scene in scenes if isinstance(scene, dict)}

        score = 4.0
        for required in {"hook", "setup", "build", "twist", "loop"}:
            if required in roles:
                score += 1.2

        return min(round(score, 2), 10.0)

    def _recommendations(self, weak_points: list[str]) -> list[str]:
        mapping = {
            "low_over_exaggeration": "زود مبالغة بصرية واضحة في الحجم أو النتيجة.",
            "low_unexpected_behavior": "أضف تصرف غريب وآمن من العنصر الرئيسي.",
            "weak_hook": "استخدم hook أقصر وأكثر فضولًا.",
            "weak_scene_structure": "حافظ على structure: hook → setup → build → twist → loop.",
        }

        return [mapping.get(point, point) for point in weak_points]
EOF

cat > src/modules/auto_learning_loop.py <<'EOF'
from __future__ import annotations

from typing import Any

from src.modules.logger import get_logger
from src.modules.performance_store import PerformanceStore
from src.modules.platform_learning_engine import PlatformLearningEngine
from src.modules.platform_performance_analyzer import PlatformPerformanceAnalyzer

logger = get_logger("auto_learning_loop")


class AutoLearningLoop:
    def __init__(self) -> None:
        self.performance_store = PerformanceStore()
        self.analyzer = PlatformPerformanceAnalyzer()
        self.learning_engine = PlatformLearningEngine()

    def run(self) -> dict[str, Any]:
        records = self.performance_store.load_records()

        if not records:
            return {
                "status": "empty",
                "message": "No performance records yet.",
                "memory": self.learning_engine.load_memory(),
            }

        analysis = self.analyzer.analyze(records)
        self.performance_store.save_summary(analysis)

        memory = self.learning_engine.update_memory(analysis)

        result = {
            "status": "completed",
            "records_analyzed": len(records),
            "analysis": analysis,
            "memory": memory,
            "next_actions": self._next_actions(analysis),
        }

        logger.info("AutoLearningLoop completed")
        return result

    def add_manual_metrics(
        self,
        *,
        platform: str,
        publish_id: str,
        run_id: str,
        metrics: dict[str, Any],
        content_meta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        record = self.performance_store.add_record(
            publish_id=publish_id,
            run_id=run_id,
            platform=platform,
            metrics=metrics,
            content_meta=content_meta or {},
        )

        return {
            "success": True,
            "record": record,
        }

    def _next_actions(self, analysis: dict[str, Any]) -> list[str]:
        recs = analysis.get("recommendations", []) or []

        if recs:
            return recs[:5]

        return ["Collect more performance data before changing strategy."]
EOF

cat > src/modules/learning_report_builder.py <<'EOF'
from __future__ import annotations

from typing import Any


class LearningReportBuilder:
    def build_telegram_report(self, learning_result: dict[str, Any]) -> str:
        status = learning_result.get("status")

        if status == "empty":
            return "📊 Learning Loop\n\nلا توجد بيانات أداء كافية حتى الآن."

        analysis = learning_result.get("analysis", {}) or {}
        platforms = analysis.get("platforms", {}) or {}
        next_actions = learning_result.get("next_actions", []) or []

        lines = [
            "📊 Auto Learning Report",
            "",
            f"Status: {status}",
            f"Records Analyzed: {learning_result.get('records_analyzed', 0)}",
            "",
            "Platforms:",
        ]

        for platform, data in platforms.items():
            lines.append(
                f"- {platform}: score={data.get('performance_score')} "
                f"views={data.get('total_views')}"
            )

        lines.append("")
        lines.append("Next Actions:")

        for action in next_actions[:5]:
            lines.append(f"- {action}")

        return "\n".join(lines)
EOF

cat > setup_commands.txt <<'EOF'
python -m py_compile src/modules/hook_patterns.py
python -m py_compile src/modules/hook_scorer.py
python -m py_compile src/modules/hook_engine.py
python -m py_compile src/modules/visual_logic_engine.py
python -m py_compile src/modules/scene_builder.py
python -m py_compile src/modules/fusion_upgrade.py
python -m py_compile src/modules/auto_learning_loop.py
python -m py_compile src/modules/learning_report_builder.py

python main.py dry-run
python main.py run
python main.py bot
EOF

echo "Setup finished."
echo "اختبر بالأوامر الموجودة في setup_commands.txt"