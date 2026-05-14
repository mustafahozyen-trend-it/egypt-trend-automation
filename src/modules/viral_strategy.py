import random


class ViralContentStrategy:
    def __init__(self):
        self.modes = [
            ("satisfying", 0.7),
            ("ai_weird", 0.3),
        ]

    def choose_mode(self):
        r = random.random()
        cumulative = 0

        for mode, weight in self.modes:
            cumulative += weight
            if r <= cumulative:
                return mode

        return "satisfying"

    def transform(self, trend):
        mode = self.choose_mode()
        title = getattr(trend, "title", "visual trend")

        if mode == "satisfying":
            return {
                "type": "satisfying",
                "hook": "مش هتقدر تبطل تتفرج 👀",
                "caption_ar": "مش هتقدر تبطل تتفرج 👀",
                "caption_en": "You cannot stop watching this 👀",
                "image_prompt": f"abstract satisfying visual loop inspired by {title}, seamless pattern, smooth motion, no text, no logo, no people",
                "video_prompt": f"6 second seamless looping animation inspired by {title}, satisfying motion, hypnotic pattern, no cuts, no text, no logo, no people",
            }

        return {
            "type": "ai_weird",
            "hook": "Wait for it... 🤯",
            "caption_ar": "استنى التحول 🤯",
            "caption_en": "Wait for the transformation 🤯",
            "image_prompt": f"surreal abstract AI transformation inspired by {title}, strange morphing shapes, no text, no logo, no real people",
            "video_prompt": f"6 second weird seamless loop inspired by {title}, unexpected morphing transformation, smooth motion, no text, no logo, no real people",
        }
