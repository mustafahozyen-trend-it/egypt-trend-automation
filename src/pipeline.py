from __future__ import annotations
from src.modules.output_formatter import format_publish_output

from src.modules.publish_optimizer import PublishOptimizer
from src.modules.viral_strategy import ViralContentStrategy
from src.modules.viral_pattern_engine import ViralPatternEngine

import asyncio
from dotenv import load_dotenv
load_dotenv()
import json
from dotenv import load_dotenv
load_dotenv()
import uuid
from dotenv import load_dotenv
load_dotenv()
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from src.modules.super_creative_engine import SuperCreativeEngine
from src.modules.decision_engine import DecisionEngine
from src.modules.workflow_controller import WorkflowController
from src.modules.viral_strategy import ViralContentStrategy

# adapters
from src.adapters.hook_adapter import HookEngineAdapter
from src.adapters.scene_adapter import SceneBuilderAdapter
from src.adapters.fusion_adapter import FusionUpgradeAdapter

# direct modules
from src.modules.platform_selector import PlatformSelector
from src.modules.caption_builder import CaptionBuilder
from src.modules.hashtag_engine import HashtagEngine
from src.modules.publishing_builder import PublishingBuilder
from src.modules.publishing_queue import PublishingQueue
from src.modules.auto_learning_loop import AutoLearningLoop
from src.modules.account_manager import AccountManager
from src.modules.anti_spam_guard import AntiSpamGuard

# Actual platform publisher manager
from src.modules.platform_publishers import PlatformPublishManager
from src.utils.models import ContentPackage, PlatformName, GeneratedAsset

class Status:
    def __init__(self, value: str):
        self.value = value
        self.publish_optimizer = PublishOptimizer()


class RunStatus:
    RUNNING = Status("running")
    COMPLETED = Status("completed")
    FAILED = Status("failed")
    SKIPPED = Status("skipped")


@dataclass
class PipelineRun:
    dry_run: bool = False
    run_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: Status = field(default_factory=lambda: RunStatus.RUNNING)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    selected_trend: Any = None

    def mark_completed(self, status: Status) -> None:
        self.status = status


class Pipeline:
    def __init__(self) -> None:
        self.storage = Path("artifacts/runs")
        self.storage.mkdir(parents=True, exist_ok=True)
        self.publish_optimizer = PublishOptimizer()
        self.video_enabled = True
        self.viral_pattern_engine = ViralPatternEngine()

        # adapters
        self.hook_engine = HookEngineAdapter()
        self.scene_builder = SceneBuilderAdapter()
        self.fusion_upgrade = FusionUpgradeAdapter()

        # direct modules
        self.platform_selector = PlatformSelector()
        self.caption_builder = CaptionBuilder()
        self.hashtag_engine = HashtagEngine()
        self.publishing_builder = PublishingBuilder()
        self.publishing_queue = PublishingQueue()
        self.auto_learning_loop = AutoLearningLoop()
        self.account_manager = AccountManager()
        self.anti_spam_guard = AntiSpamGuard()
        self.viral_strategy = ViralContentStrategy()

        # Platform publisher manager (actual social media posting)
        self.publisher_manager = PlatformPublishManager()

    def _save_json(self, run_id: str, filename: str, data: Any) -> None:
        safe_run_id = re.sub(r'[^a-zA-Z0-9_-]', '', run_id)
        run_dir = self.storage / safe_run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / filename).write_text(
            json.dumps(data, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )

    async def execute(self, dry_run: bool = False) -> PipelineRun:
        run = PipelineRun(dry_run=dry_run)
        run_id = run.run_id[:12]

        try:
            self._save_json(run_id, "run_start.json", {
                "run_id": run_id,
                "dry_run": dry_run,
                "started_at": datetime.utcnow().isoformat(),
            })

            learning_snapshot = self._safe_call(
                self.auto_learning_loop,
                "run",
                fallback={"status": "empty"},
            )
            self._save_json(run_id, "learning_snapshot.json", learning_snapshot)

            viral_pattern = self.viral_pattern_engine.build()

            idea = {
                "source": viral_pattern["source"],
                "pattern_id": viral_pattern["pattern_id"],
                "idea_title": viral_pattern["title"],
                "primary_trigger": "visual_retention",
                "visual_core": "motion based abstract visual",
                "one_image_scene": "smooth looping visual satisfying motion",
                "reach_score": 7,
                "confidence_score": 7,
            }
            fusion = {
                "decision": "approve",
                "visual_score": 8,
                "retention_score": 8,
                "fusion_score": 8,
                "over_exaggeration_score": 8,
                "unexpected_behavior_score": 8,
                "open_loop_question": "إيه اللي هيحصل؟",
                "visual_hook": idea["one_image_scene"],
                "loop_design": "آخر لقطة ترجع لأول لقطة",
            }

            hook_result = self._safe_call(
                self.hook_engine,
                "generate",
                fallback={
                    "decision": "approve",
                    "best_hook": {
                        "type": "curiosity",
                        "text": "استنى... فيه حاجة غريبة هتحصل",
                        "score": 8,
                    },
                    "hooks": [],
                    "top_3": [],
                },
                idea=idea,
                fusion=fusion,
            )

            scene_plan = self._safe_call(
                self.scene_builder,
                "build",
                fallback={
                    "decision": "approve",
                    "structure": "hook_setup_build_twist_loop",
                    "scenes": [],
                },
                idea=idea,
                hook_result=hook_result,
                fusion=fusion,
            )

            fusion_upgrade = self._safe_call(
                self.fusion_upgrade,
                "upgrade",
                fallback={
                    "decision": "approve",
                    "upgraded_fusion_score": 8,
                    "weak_points": [],
                },
                fusion=fusion,
                hook_result=hook_result,
                scene_plan=scene_plan,
            )

            platform_result = self._safe_call(
                self.platform_selector,
                "select",
                fallback={"best_platform": "tiktok", "score": 7},
                fusion=fusion,
            )

            platform = platform_result.get("best_platform") or "tiktok"

            caption = self._safe_call(
                self.caption_builder,
                "build",
                fallback=f"{idea['idea_title']} 😅🔥\n\nاكتب رأيك في الكومنت 👇",
                idea=idea,
            )

            hashtags = self._safe_call(
                self.hashtag_engine,
                "generate",
                fallback=["#shorts", "#viral", "#cartoon", "#funny"],
            )

            content = {
                "hook": hook_result.get("best_hook", {}).get("text", ""),
                "idea": idea,
                "fusion": fusion,
                "scene_plan": scene_plan,
                "fusion_upgrade": fusion_upgrade,
                "asset_type": "manual_video_generation",
                "video_style": "satisfying_visual_loop",
                "video_duration_seconds": 6,
                "video_prompt": viral_pattern["video_prompt"],
                "negative_prompt": viral_pattern.get("negative_prompt", ""),
            }

            caption = self.publish_optimizer.build_caption(viral_pattern["pattern_id"])
            hashtags = self.publish_optimizer.build_hashtags(viral_pattern["pattern_id"])

            publish_item = self._safe_call(
                self.publishing_builder,
                "build",
                fallback={
                    "publish_id": str(uuid.uuid4())[:8],
                    "run_id": run_id,
                    "platform": platform,
                    "content": content,
                    "caption": caption,
                    "hashtags": hashtags,
                    "status": "pending_review",
                    "human_approved": False,
                    "requires_human_approval": True,
                },
                run_id=run_id,
                platform=platform,
                content=content,
                caption=caption,
                hashtags=hashtags,
            )

            spam_check = self._safe_call(
                self.anti_spam_guard,
                "check",
                fallback={"allowed": True},
                publish_item=publish_item,
            )

            if not spam_check.get("allowed", True):
                run.warnings.append(f"Blocked by anti-spam: {spam_check.get('reason')}")
                run.mark_completed(RunStatus.SKIPPED)
            else:
                if self.publishing_queue:
                    self._safe_call(self.publishing_queue, "add", fallback=publish_item, item=publish_item)

                # ========== ACTUAL SOCIAL MEDIA PUBLISHING ==========
                if not dry_run and self.publisher_manager:
                    # Build a minimal ContentPackage from available data
                    content_package = ContentPackage(
                        trend_title=idea.get("idea_title", ""),
                        content_angle="visual_retention",
                        hook=hook_result.get("best_hook", {}).get("text", ""),
                        caption_ar=caption,
                        caption_en=caption,
                        hashtags_ar=hashtags if isinstance(hashtags, list) else [hashtags],
                        hashtags_en=[],
                        platform_variants={
                            "facebook": {"caption": caption, "hashtags": " ".join(hashtags if isinstance(hashtags, list) else [hashtags])},
                            "instagram": {"caption": caption, "hashtags": " ".join(hashtags if isinstance(hashtags, list) else [hashtags])},
                            "tiktok": {"caption": caption, "hashtags": " ".join(hashtags if isinstance(hashtags, list) else [hashtags])},
                        }
                    )
                    results = await self.publisher_manager.publish_all(
                        content=content_package,
                        image=None,
                        video=None
                    )
                    for res in results:
                        if res.success:
                            run.warnings.append(f"Published to {res.platform.value}: {res.post_url or res.message_id}")
                        else:
                            run.warnings.append(f"Failed to publish to {res.platform.value}: {res.error_message}")
                # =========================================================

                run.mark_completed(RunStatus.COMPLETED)

            self._save_json(run_id, "idea.json", idea)
            self._save_json(run_id, "hook_result.json", hook_result)
            self._save_json(run_id, "scene_plan.json", scene_plan)
            self._save_json(run_id, "fusion_upgrade.json", fusion_upgrade)
            self._save_json(run_id, "platform_result.json", platform_result)
            self._save_json(run_id, "publish_item.json", publish_item)
            self._save_json(run_id, "formatted_publish_item.json", format_publish_output(publish_item))
            self._save_json(
                run_id,
                "formatted_publish_output.json",
                format_publish_output(publish_item),
            )
            self._save_json(run_id, "run_result.json", {
                "run_id": run_id,
                "status": run.status.value,
                "errors": run.errors,
                "warnings": run.warnings,
            })

            return run

        except Exception as e:
            run.errors.append(str(e))
            run.mark_completed(RunStatus.FAILED)
            self._save_json(run_id, "error.json", {"error": str(e)})
            return run

    def _safe_call(self, obj: Any, method: str, fallback: Any, **kwargs: Any) -> Any:
        if obj is None:
            return fallback
        try:
            fn = getattr(obj, method)
            return fn(**kwargs)
        except Exception:
            return fallback

