from typing import Any


class WorkflowController:
    def __init__(self) -> None:
        pass

    async def run(
        self,
        decision: Any,
        content: Any,
        creative_package: dict,
    ) -> dict:

        mode = getattr(decision, "mode", "image_only")

        result = {
            "mode": mode,
            "content": {},
            "workflow_path": "",
        }

        # =========================
        # IMAGE ONLY
        # =========================
        if mode == "image_only":
            result["workflow_path"] = "image_pipeline"
            result["content"] = {
                "type": "image",
                "image_prompt": content.image_prompt,
                "caption": content.caption_ar,
                "hashtags": content.hashtags_ar,
            }

        # =========================
        # IMAGE → VIDEO
        # =========================
        elif mode == "image_to_video":
            result["workflow_path"] = "image_to_video_pipeline"
            result["content"] = {
                "type": "video",
                "image_prompt": content.image_prompt,
                "video_prompt": content.video_prompt,
                "caption": content.caption_ar,
                "hashtags": content.hashtags_ar,
            }

        # =========================
        # TEXT → VIDEO
        # =========================
        elif mode == "text_to_video":
            result["workflow_path"] = "text_to_video_pipeline"
            result["content"] = {
                "type": "video",
                "video_prompt": content.video_prompt,
                "caption": content.caption_ar,
                "hashtags": content.hashtags_ar,
            }

        else:
            result["workflow_path"] = "fallback"
            result["content"] = {
                "type": "image",
                "image_prompt": content.image_prompt,
            }

        return result