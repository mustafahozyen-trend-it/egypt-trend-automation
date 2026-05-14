from __future__ import annotations

import json
from pathlib import Path


class PlatformLearningEngine:

    def __init__(self):
        self.path = Path("artifacts/performance/memory.json")

    def load_memory(self):

        if not self.path.exists():
            return {}

        try:
            return json.loads(self.path.read_text())
        except:
            return {}

    def update_memory(self, analysis):

        memory = self.load_memory()

        memory["last_update"] = analysis
        memory["updated"] = True

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(memory, indent=2, ensure_ascii=False))

        return memory