import random


class PublishOptimizer:

    def __init__(self):
        # Hooks حسب نوع الفيديو
        self.hooks = {
            "satisfying": [
                "استنى للنهاية...",
                "مش هتعرف تبطل تتفرج 👀",
                "ركز كويس في اللي جاي 👇",
            ],
            "weird": [
                "في حاجة غريبة هتحصل 👀",
                "انت شايف اللي انا شايفه؟ 🤯",
                "استنى اللحظة دي...",
            ],
        }

        # Body text
        self.bodies = [
            "هتفهم ليه الناس بتعيد الفيديو ده 👀",
            "خلي عينك على الحركة...",
            "ركز في آخر ثانية...",
            "قولّي شفت إيه 👇",
        ]

        # Hashtags حسب النيش
        self.hashtags_map = {
            "satisfying": [
                "#satisfying",
                "#oddlysatisfying",
                "#loop",
                "#viral",
                "#fyp",
            ],
            "abstract": [
                "#abstract",
                "#visual",
                "#aesthetic",
                "#loop",
                "#viral",
            ],
        }

    def detect_type(self, pattern_id):
        if "sand" in pattern_id or "liquid" in pattern_id:
            return "satisfying"
        if "glass" in pattern_id or "morph" in pattern_id:
            return "weird"
        return "satisfying"

    def build_caption(self, pattern_id):
        content_type = self.detect_type(pattern_id)

        hook = random.choice(self.hooks.get(content_type, self.hooks["satisfying"]))
        body = random.choice(self.bodies)

        caption = f"{hook}\n\n{body}"

        return caption

    def build_hashtags(self, pattern_id):
        content_type = self.detect_type(pattern_id)
        return self.hashtags_map.get(content_type, self.hashtags_map["satisfying"])
