"""Main pipeline orchestrator for the Egypt Daily Trend Automation System.

Coordinates all modules into a complete end-to-end pipeline:
collect -> normalize -> score -> select -> safety-check -> generate content ->
generate image -> generate video -> approval -> telegram -> social platforms
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any, Optional

from src.modules.approval_handler import ApprovalHandler
from src.modules.artifact_store import ArtifactStore
from src.modules.config_manager import get_config
from src.modules.content_generator import ContentGenerator
from src.modules.image_generator import ImageGenerator
from src.modules.logger import RunContext, get_logger, setup_logging
from src.modules.platform_publishers import PlatformPublishManager
from src.modules.research_collectors import ResearchCollectorManager
from src.modules.safety_gate import SafetyGate
from src.modules.signal_normalizer import SignalNormalizer
from src.modules.telegram_delivery import TelegramDelivery
from src.modules.trend_scoring import TrendScorer
from src.modules.trend_selector import TrendSelector, format_trend_report
from src.modules.video_generator import VideoGenerator
from src.utils.models import (
    ContentPackage,
    GeneratedAsset,
    PipelineRun,
    RunStatus,
    ScoredTrend,
)

logger = get_logger("pipeline")


class Pipeline:
    """Main pipeline orchestrator.

    Executes the complete trend-to-content workflow:

    1. Collect trend data from multiple sources
    2. Normalize and deduplicate
    3. Score with weighted multi-factor analysis
    4. Select the best trend
    5. Safety/compliance check
    6. Generate content package (captions, prompts, hashtags)
    7. Generate image via Gemini
    8. Generate video
    9. Handle approval (if enabled)
    10. Deliver to Telegram
    11. Publish to social platforms
    12. Store all artifacts
    """

    def __init__(self) -> None:
        self.config = get_config()
        self.artifact_store = ArtifactStore(
            str(self.config.storage_base_path)
        )

        # Initialize modules
        self.collectors = ResearchCollectorManager()
        self.normalizer = SignalNormalizer()
        self.scorer = TrendScorer()
        self.selector = TrendSelector()
        self.safety_gate = SafetyGate()
        self.content_generator = ContentGenerator()
        self.image_generator = ImageGenerator(self.artifact_store)
        self.video_generator = VideoGenerator(self.artifact_store)
        self.telegram = TelegramDelivery()
        self.approval_handler = ApprovalHandler(self.telegram)
        self.platform_publisher = PlatformPublishManager()

    def _print_generated_content(self, selected: ScoredTrend, content: ContentPackage) -> None:
        """Print generated content clearly in terminal for local review."""
        try:
            print("\n================ GENERATED CONTENT ================\n")
            print(f"TITLE: {selected.trend.title}")

            print("\n--- HOOK ---\n")
            print(content.hook)

            print("\n--- ARABIC CAPTION ---\n")
            print(content.caption_ar)

            print("\n--- ENGLISH CAPTION ---\n")
            print(content.caption_en)

            print("\n--- HASHTAGS AR ---\n")
            print(" ".join(content.hashtags_ar))

            print("\n--- HASHTAGS EN ---\n")
            print(" ".join(content.hashtags_en))

            print("\n--- IMAGE PROMPT ---\n")
            print(content.image_prompt)

            print("\n--- VIDEO PROMPT ---\n")
            print(content.video_prompt)

            print("\n==================================================\n")
        except Exception as e:
            logger.warning(f"Failed to print generated content to console: {e}")

    async def execute(self, dry_run: bool = False) -> PipelineRun:
        """Execute the complete pipeline.

        Args:
            dry_run: If True, skip actual generation and publishing.

        Returns:
            PipelineRun with complete execution record.
        """
        # Initialize run
        run = PipelineRun(dry_run=dry_run)
        run.status = RunStatus.RUNNING

        # Set up logging for this run
        run_id = run.run_id[:12]
        RunContext.start_run(run_id)
        setup_logging(
            level=self.config.get("logging.level", "INFO"),
            log_dir=self.config.get("logging.log_dir", "./logs"),
            structured=self.config.get("logging.structured", True),
            run_id=run_id,
        )

        logger.info(f"{'='*60}")
        logger.info(f"PIPELINE RUN STARTED: {run_id}")
        logger.info(f"Mode: {'DRY RUN' if dry_run else 'PRODUCTION'}")
        logger.info(f"{'='*60}")

        # Create run directory
        self.artifact_store.create_run_directory(run_id)

        try:
            # ============================================================
            # PHASE 1: TREND INTELLIGENCE
            # ============================================================
            logger.info("--- PHASE 1: Trend Intelligence ---")

            # 1.1 Collect raw trends
            raw_trends = await self.collectors.collect_all()
            run.raw_trends_count = len(raw_trends)
            logger.info(f"Collected {len(raw_trends)} raw trends")

            if not raw_trends:
                run.errors.append("No trends collected from any source")
                run.mark_completed(RunStatus.FAILED)
                await self._send_failure_report(run)
                return run

            # Save raw trend data
            self.artifact_store.save_json(
                run_id, "raw_trends.json",
                [t.model_dump() for t in raw_trends]
            )

            # 1.2 Normalize
            normalized = self.normalizer.normalize(raw_trends)
            run.normalized_trends_count = len(normalized)
            logger.info(f"Normalized to {len(normalized)} unique trends")

            if not normalized:
                run.errors.append("Normalization produced no trends")
                run.mark_completed(RunStatus.FAILED)
                await self._send_failure_report(run)
                return run

            # Save normalized data
            self.artifact_store.save_json(
                run_id, "normalized_trends.json",
                [t.model_dump() for t in normalized]
            )

            # 1.3 Score
            scored = self.scorer.score_trends(normalized)
            run.scored_trends = scored

            # Save scored data
            self.artifact_store.save_json(
                run_id, "scored_trends.json",
                [t.model_dump() for t in scored]
            )

            # 1.4 Select
            selected, top_10 = self.selector.select(scored)
            run.selected_trend = selected

            # Save selection report
            report = format_trend_report(selected, top_10)
            self.artifact_store.save_json(
                run_id, "selection_report.json",
                {"report": report, "selected": selected.model_dump() if selected else None}
            )

            if not selected:
                logger.warning("No trend selected - all filtered out")
                run.warnings.append("No trend passed selection filters")
                run.mark_completed(RunStatus.SKIPPED)
                await self._send_no_trend_report(run, top_10)
                return run

            logger.info(f"Selected: '{selected.trend.title}' (score: {selected.score.weighted_total:.3f})")

            # ============================================================
            # PHASE 2: SAFETY CHECK
            # ============================================================
            logger.info("--- PHASE 2: Safety Check ---")

            safety_result = self.safety_gate.check_trend(selected.trend)
            run.safety_check = safety_result

            self.artifact_store.save_json(
                run_id, "safety_check.json", safety_result.model_dump()
            )

            if not safety_result.passed:
                logger.warning(
                    f"Safety check FAILED: {safety_result.details}"
                )
                run.warnings.append(
                    f"Safety check blocked: {safety_result.details}"
                )
                run.mark_completed(RunStatus.SKIPPED)
                await self._send_safety_blocked_report(run, selected, safety_result, top_10)
                return run

            if safety_result.warnings:
                for w in safety_result.warnings:
                    run.warnings.append(f"Safety warning: {w}")

            if dry_run:
                logger.info("DRY RUN - Skipping content generation and delivery")
                run.mark_completed(RunStatus.COMPLETED)

                # Save run metadata
                self._save_run_metadata(run)
                return run

            # ============================================================
            # PHASE 3: CONTENT GENERATION
            # ============================================================
            logger.info("--- PHASE 3: Content Generation ---")

            # 3.1 Generate content package
            content = await self.content_generator.generate(selected)
            run.content_package = content

            self.artifact_store.save_json(
                run_id, "content_package.json", content.model_dump()
            )

            # Print generated content to console for immediate review
            self._print_generated_content(selected, content)

            # 3.2 Content safety check
            content_safety = self.safety_gate.check_content(content)
            if not content_safety.passed:
                logger.warning(
                    "Generated content failed safety check. "
                    "Regenerating with safer parameters..."
                )
                # Try fallback content
                content = self.content_generator._generate_fallback(selected)
                run.content_package = content
                run.warnings.append("Used fallback content due to safety concerns")

                # Print fallback content as well
                self._print_generated_content(selected, content)

            # ============================================================
            # PHASE 4: ASSET GENERATION
            # ============================================================
            logger.info("--- PHASE 4: Asset Generation ---")

            # 4.1 Generate image
            image_asset = await self.image_generator.generate(content, run_id)
            run.generated_image = image_asset

            if not image_asset.success:
                run.warnings.append(
                    f"Image generation failed: {image_asset.error_message}"
                )

            # 4.2 Generate video
            video_asset = await self.video_generator.generate(
                content, run_id,
                image_path=image_asset.file_path if image_asset.success else None,
            )
            run.generated_video = video_asset

            if not video_asset.success:
                run.warnings.append(
                    f"Video generation failed: {video_asset.error_message}"
                )

            # ============================================================
            # PHASE 5: APPROVAL (if enabled)
            # ============================================================
            if self.config.approval_mode:
                logger.info("--- PHASE 5: Approval ---")
                run.status = RunStatus.AWAITING_APPROVAL

                approved = await self.approval_handler.request_approval(
                    content, image_asset, video_asset, run_id
                )

                if not approved:
                    logger.info("Content not approved - skipping publishing")
                    run.mark_completed(RunStatus.SKIPPED)
                    run.warnings.append("Content rejected during approval")
                    self._save_run_metadata(run)
                    return run

            # ============================================================
            # PHASE 6: DELIVERY
            # ============================================================
            logger.info("--- PHASE 6: Delivery ---")

            # 6.1 Send to Telegram
            caption_text = (
                f"<b>{content.hook}</b>\n\n"
                f"{content.caption_ar}\n\n"
                f"{' '.join(content.hashtags_ar[:5])}"
            )

            # Send image
            if image_asset.success:
                img_result = await self.telegram.send_image(
                    image_asset, caption_text
                )
                logger.info(f"Telegram image: {'sent' if img_result.success else 'failed'}")

            # Send video
            if video_asset.success:
                vid_result = await self.telegram.send_video(
                    video_asset, caption_text
                )
                logger.info(f"Telegram video: {'sent' if vid_result.success else 'failed'}")

            # Send report
            report_result = await self.telegram.send_report(
                run, selected, top_10, content
            )
            run.telegram_delivery = report_result
            logger.info(f"Telegram report: {'sent' if report_result.success else 'failed'}")

            # 6.2 Publish to social platforms
            platform_results = await self.platform_publisher.publish_all(
                content, image_asset, video_asset
            )
            run.platform_deliveries = platform_results

            for pr in platform_results:
                status = "success" if pr.success else "failed"
                logger.info(f"{pr.platform.value}: {status}")
                if not pr.success and pr.error_message:
                    run.warnings.append(
                        f"{pr.platform.value}: {pr.error_message}"
                    )

            # ============================================================
            # PHASE 7: FINALIZE
            # ============================================================
            logger.info("--- PHASE 7: Finalize ---")

            run.mark_completed(RunStatus.COMPLETED)
            self._save_run_metadata(run)

            logger.info(f"{'='*60}")
            logger.info(f"PIPELINE RUN COMPLETED: {run_id}")
            logger.info(f"Status: {run.status.value}")
            logger.info(f"Trend: {selected.trend.title}")
            logger.info(f"Image: {'generated' if image_asset.success else 'failed'}")
            logger.info(f"Video: {'generated' if video_asset.success else 'failed'}")
            logger.info(f"Telegram: {'delivered' if report_result.success else 'failed'}")
            logger.info(f"Warnings: {len(run.warnings)}")
            logger.info(f"Errors: {len(run.errors)}")
            logger.info(f"{'='*60}")

            # Print final content summary again at end of run
            self._print_generated_content(selected, content)

        except Exception as e:
            logger.error(f"Pipeline failed with error: {e}", exc_info=True)
            run.errors.append(str(e))
            run.mark_completed(RunStatus.FAILED)
            self._save_run_metadata(run)

            # Try to send failure notification
            try:
                await self._send_failure_report(run)
            except Exception:
                logger.error("Failed to send failure notification")

        finally:
            RunContext.end_run()

        return run

    def _save_run_metadata(self, run: PipelineRun) -> None:
        """Save complete run metadata."""
        run_id = run.run_id[:12]
        self.artifact_store.save_run_metadata(
            run_id,
            {
                "run_id": run.run_id,
                "status": run.status.value,
                "dry_run": run.dry_run,
                "started_at": run.started_at.isoformat(),
                "completed_at": run.completed_at.isoformat() if run.completed_at else None,
                "raw_trends_count": run.raw_trends_count,
                "normalized_trends_count": run.normalized_trends_count,
                "selected_trend": run.selected_trend.trend.title if run.selected_trend else None,
                "selected_score": run.selected_trend.score.weighted_total if run.selected_trend else None,
                "image_generated": run.generated_image.success if run.generated_image else False,
                "video_generated": run.generated_video.success if run.generated_video else False,
                "telegram_delivered": run.telegram_delivery.success if run.telegram_delivery else False,
                "platform_results": {
                    d.platform.value: d.success for d in run.platform_deliveries
                },
                "errors": run.errors,
                "warnings": run.warnings,
            },
        )

    async def _send_failure_report(self, run: PipelineRun) -> None:
        """Send a failure notification via Telegram."""
        msg = (
            f"⚠️ <b>Pipeline Run Failed</b>\n\n"
            f"Run ID: <code>{run.run_id[:12]}</code>\n"
            f"Status: {run.status.value}\n"
            f"Errors:\n"
        )
        for err in run.errors[:5]:
            msg += f"  • {err[:100]}\n"
        if run.warnings:
            msg += f"\nWarnings: {len(run.warnings)}\n"

        await self.telegram._send_message(msg, parse_mode="HTML")

    async def _send_no_trend_report(
        self, run: PipelineRun, top_10: list[ScoredTrend]
    ) -> None:
        """Send a report when no trend was selected."""
        msg = (
            f"ℹ️ <b>No Trend Selected Today</b>\n\n"
            f"Run ID: <code>{run.run_id[:12]}</code>\n"
            f"All {run.normalized_trends_count} candidates were filtered out.\n\n"
            f"<b>Top candidates (all rejected):</b>\n"
        )
        for i, t in enumerate(top_10[:5], 1):
            msg += (
                f"  {i}. [{t.score.weighted_total:.3f}] {t.trend.title[:30]}\n"
                f"     Reason: {t.rejection_reason or 'N/A'}\n"
            )

        await self.telegram._send_message(msg, parse_mode="HTML")

    async def _send_safety_blocked_report(
        self,
        run: PipelineRun,
        selected: ScoredTrend,
        safety_result: Any,
        top_10: list[ScoredTrend],
    ) -> None:
        """Send a report when safety gate blocks the selected trend."""
        msg = (
            f"🛑 <b>Safety Gate Blocked Content</b>\n\n"
            f"Run ID: <code>{run.run_id[:12]}</code>\n"
            f"Trend: {selected.trend.title}\n"
            f"Safety Level: {safety_result.safety_level.value}\n"
            f"Risk Score: {safety_result.risk_score:.2f}\n"
            f"Issues:\n"
        )
        for issue in safety_result.issues[:5]:
            msg += f"  • {issue}\n"

        await self.telegram._send_message(msg, parse_mode="HTML")