from __future__ import annotations


class AntiSpamGuard:

    def check(self, publish_item):

        caption = publish_item.get("caption", "")

        if caption.count("#") > 15:
            return {"allowed": False, "reason": "too_many_hashtags"}

        if len(caption) < 5:
            return {"allowed": False, "reason": "caption_too_short"}

        return {"allowed": True}