from __future__ import annotations

from typing import Any

from src.modules.logger import get_logger

logger = get_logger("preview_builder")


class PreviewBuilder:
    """Builds human-readable previews for review before publishing."""

    def build_publish_preview(
        self,
        *,
        publish_item: dict[str, Any],
        media_item: dict[str, Any] | None = None,
        policy_result: dict[str, Any] | None = None,
        director_result: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        media_item = media_item or {}
        policy_result = policy_result or {}
        director_result = director_result or {}

        content = publish_item.get("content", {}) or {}

        preview = {
            "preview_type": "publish_item",
            "publish_id": publish_item.get("publish_id"),
            "run_id": publish_item.get("run_id"),
            "platform": publish_item.get("platform"),
            "status": publish_item.get("status"),
            "human_approved": publish_item.get("human_approved"),
            "asset_path": publish_item.get("asset_path"),
            "media_path": media_item.get("file_path", ""),
            "hook": content.get("hook", ""),
            "caption": publish_item.get("caption", ""),
            "hashtags": publish_item.get("hashtags", []),
            "policy_decision": policy_result.get("decision", ""),
            "policy_issues": policy_result.get("issues", []),
            "policy_warnings": policy_result.get("warnings", []),
            "director_decision": director_result.get("decision", ""),
            "director_summary": director_result.get("summary", ""),
            "telegram_text": self.format_for_telegram(
                publish_item=publish_item,
                media_item=media_item,
                policy_result=policy_result,
                director_result=director_result,
            ),
        }

        logger.info(f"Preview built for publish_id={publish_item.get('publish_id')}")
        return preview

    def format_for_telegram(
        self,
        *,
        publish_item: dict[str, Any],
        media_item: dict[str, Any] | None = None,
        policy_result: dict[str, Any] | None = None,
        director_result: dict[str, Any] | None = None,
    ) -> str:
        media_item = media_item or {}
        policy_result = policy_result or {}
        director_result = director_result or {}

        content = publish_item.get("content", {}) or {}
        hashtags = publish_item.get("hashtags", []) or []

        lines = [
            "🎬 Publishing Preview",
            "",
            f"ID: {publish_item.get('publish_id')}",
            f"Run ID: {publish_item.get('run_id')}",
            f"Platform: {publish_item.get('platform')}",
            f"Status: {publish_item.get('status')}",
            f"Human Approved: {publish_item.get('human_approved')}",
            "",
            "🧲 Hook:",
            str(content.get("hook", ""))[:500],
            "",
            "📝 Caption:",
            str(publish_item.get("caption", ""))[:900],
            "",
            "🏷 Hashtags:",
            " ".join(str(tag) for tag in hashtags)[:500],
            "",
            "🖼 Media:",
            str(media_item.get("file_path") or publish_item.get("asset_path") or "not linked"),
            "",
            "🛡 Policy:",
            f"Decision: {policy_result.get('decision', 'not_checked')}",
            f"Issues: {', '.join(policy_result.get('issues', []) or []) or 'none'}",
            f"Warnings: {', '.join(policy_result.get('warnings', []) or []) or 'none'}",
            "",
            "🧠 Director:",
            f"Decision: {director_result.get('decision', 'not_checked')}",
            f"Summary: {director_result.get('summary', '')}",
            "",
            "الأوامر:",
            f"/approve publish {publish_item.get('publish_id')}",
            f"/reject publish {publish_item.get('publish_id')}",
            f"/publish now {publish_item.get('publish_id')}",
        ]

        return "\n".join(lines)

    def build_image_review_preview(
        self,
        *,
        run_id: str,
        image_path: str,
        prompt: str = "",
        decision: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        decision = decision or {}

        text = (
            "🖼️ Image Review Preview\n\n"
            f"Run ID: {run_id}\n"
            f"Image: {image_path or 'not found'}\n\n"
            f"Decision: {decision.get('decision', decision.get('mode', 'unknown'))}\n\n"
            f"Prompt:\n{prompt[:1200]}\n\n"
            "الأوامر:\n"
            f"/approve image {run_id}\n"
            f"/reject image {run_id}\n"
        )

        return {
            "preview_type": "image_review",
            "run_id": run_id,
            "image_path": image_path,
            "prompt": prompt,
            "decision": decision,
            "telegram_text": text,
        }

    def build_last_run_preview(
        self,
        *,
        run_id: str,
        content_package: dict[str, Any],
        image_path: str = "",
        decision: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        decision = decision or {}

        preview_text = (
            "🧪 Last Run Preview\n\n"
            f"Run ID: {run_id}\n"
            f"Decision: {decision.get('mode', decision.get('decision', 'unknown'))}\n\n"
            f"Hook:\n{content_package.get('hook', '')}\n\n"
            f"Caption:\n{content_package.get('caption_ar', '')}\n\n"
            f"Image Prompt:\n{content_package.get('image_prompt', '')[:900]}\n\n"
            f"Image:\n{image_path or 'not found'}"
        )

        return {
            "preview_type": "last_run",
            "run_id": run_id,
            "image_path": image_path,
            "telegram_text": preview_text,
        }