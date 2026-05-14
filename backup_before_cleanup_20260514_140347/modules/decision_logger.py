import json
from datetime import datetime
from pathlib import Path

class DecisionLogger:

    def __init__(self):
        self.path = Path("artifacts/decisions.json")

    def log(self, stage, decision):

        entry = {
            "stage": stage,
            "decision": decision,
            "time": datetime.utcnow().isoformat()
        }

        data = self.load()
        data.append(entry)

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2, ensure_ascii=False))

    def load(self):

        if not self.path.exists():
            return []

        try:
            return json.loads(self.path.read_text())
        except:
            return []