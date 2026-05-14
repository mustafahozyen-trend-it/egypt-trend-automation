from __future__ import annotations

import uuid
from typing import Any


class PublishingBuilder:

    def build(
        self,
        *,
        run_id: str,
        platform: str,
        content: dict[str, Any],
        caption: str,
        hashtags: list[str],
    ):

        publish_id = str(uuid.uuid4())[:8]

        return {
            "publish_id": publish_id,
            "run_id": run_id,
            "platform": platform,
            "content": content,
            "caption": caption,
            "hashtags": hashtags,
            "status": "pending_review",
            "human_approved": False,
            "requires_human_approval": True,
        }