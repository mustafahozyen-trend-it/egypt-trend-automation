from __future__ import annotations


class CaptionBuilder:

    def build(self, idea: dict):

        title = idea.get("idea_title", "")

        caption = f"{title} 😅🔥\n\n"
        caption += "مش هتصدق اللي حصل 👀\n"
        caption += "اكتب رأيك في الكومنت 👇"

        return caption