import random


class ViralPatternEngine:
    def __init__(self):
        self.negative_prompt = (
            "no text, no logo, no watermark, no humans, no faces, no hands, "
            "no distorted geometry, no flicker, no glitches, no artifacts, "
            "no shaky camera, no chaotic motion, no low quality, no blur"
        )

        self.patterns = [
            {
                "id": "liquid_loop",
                "weight": 18,
                "title": "Liquid Loop",
                "hook": "مش هتعرف تبطل تتفرج 👀",
                "prompt": "Ultra realistic 6-second seamless looping video, macro cinematic shot of glossy liquid flowing in a circular motion, physically accurate fluid movement, consistent lighting, stable geometry, soft reflections, hypnotic natural motion, perfect first and last frame match, vertical 9:16, high contrast, clean background"
            },
            {
                "id": "sand_rebuild",
                "weight": 16,
                "title": "Sand Rebuild",
                "hook": "استنى للنهاية 👀",
                "prompt": "Ultra realistic 6-second seamless looping video, macro shot of fine sand collapsing and rebuilding itself into a smooth clean shape, natural gravity, physically accurate sand motion, stable texture, cinematic lighting, perfect infinite loop, vertical 9:16, clean background"
            },
            {
                "id": "glass_morph",
                "weight": 15,
                "title": "Glass Morph",
                "hook": "الحركة دي غريبة جدًا 🤯",
                "prompt": "Ultra realistic 6-second seamless looping video, transparent glass-like material smoothly morphing into elegant abstract shapes, soft reflections, caustic highlights, stable geometry, no distortion, perfect endless loop, vertical 9:16, minimal composition"
            },
            {
                "id": "color_merge",
                "weight": 13,
                "title": "Color Merge",
                "hook": "الألوان دي مريحة جدًا 😮",
                "prompt": "Ultra realistic 6-second seamless looping video, two vivid liquid colors merging and separating smoothly, macro detail, physically accurate fluid motion, clean background, high contrast, smooth continuous morphing, perfect loop, vertical 9:16"
            },
            {
                "id": "metal_magnetic",
                "weight": 11,
                "title": "Metal Magnetic Motion",
                "hook": "الحركة دي satisfying جدًا 🔥",
                "prompt": "Ultra realistic 6-second seamless looping video, polished metallic spheres moving in a smooth magnetic pattern, reflective surfaces, physically believable motion, stable lighting, minimal background, perfect loop, vertical 9:16"
            },
            {
                "id": "infinite_tunnel",
                "weight": 9,
                "title": "Infinite Tunnel",
                "hook": "عينك هتتسحب جوا الفيديو 👀",
                "prompt": "6-second seamless looping video, abstract infinite tunnel with smooth forward motion, clean glowing geometric lines, stable camera, hypnotic pattern, high contrast, perfect endless loop, vertical 9:16"
            },
            {
                "id": "clay_squish",
                "weight": 8,
                "title": "Clay Squish",
                "hook": "الصوت مش موجود بس هتحسه 😅",
                "prompt": "Ultra realistic 6-second seamless looping video, soft colorful clay smoothly squishing and reforming into a perfect shape, tactile macro detail, physically realistic deformation, stable lighting, clean background, perfect loop, vertical 9:16"
            },
            {
                "id": "ice_melt_reverse",
                "weight": 7,
                "title": "Ice Melt Reverse",
                "hook": "استنى التحول ده 🧊",
                "prompt": "Ultra realistic 6-second seamless looping video, crystal clear ice melting into water then reforming smoothly, macro cinematic detail, physically accurate refraction, consistent lighting, perfect reverse loop, vertical 9:16, clean background"
            },
            {
                "id": "orb_pulse",
                "weight": 6,
                "title": "Glow Pulse",
                "hook": "مريح للعين بشكل غريب ✨",
                "prompt": "6-second seamless looping video, glowing orb gently pulsing and expanding in a hypnotic rhythm, soft light, clean dark background, smooth natural motion, high contrast, perfect infinite loop, vertical 9:16"
            },
            {
                "id": "geometric_fold",
                "weight": 5,
                "title": "Geometric Fold",
                "hook": "المشهد ده بيرتاحله المخ 🧠",
                "prompt": "Ultra clean 6-second seamless looping video, abstract geometric surface folding and unfolding smoothly like paper, stable geometry, minimal design, precise motion, consistent lighting, perfect loop, vertical 9:16"
            },
        ]

    def choose_pattern(self):
        total = sum(item["weight"] for item in self.patterns)
        pick = random.uniform(0, total)
        current = 0

        for item in self.patterns:
            current += item["weight"]
            if pick <= current:
                return item

        return self.patterns[0]

    def build(self):
        pattern = self.choose_pattern()
        final_prompt = f"{pattern['prompt']}, {self.negative_prompt}"

        return {
            "source": "viral_pattern_engine",
            "pattern_id": pattern["id"],
            "title": pattern["title"],
            "hook": pattern["hook"],
            "video_prompt": final_prompt,
            "negative_prompt": self.negative_prompt,
            "video_duration_seconds": 6,
            "aspect_ratio": "9:16",
            "style": "satisfying_visual_loop",
            "goal": "views_only",
            "qc_rules": [
                "first second must be visually strong",
                "motion must be smooth and physically believable",
                "first and last frame should match for a clean loop",
                "avoid faces, hands, text, logos, and complex scenes",
                "reject output if there is flicker, distortion, or obvious AI artifacts",
            ],
        }
