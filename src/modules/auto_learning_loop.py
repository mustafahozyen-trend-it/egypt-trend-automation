from __future__ import annotations

from src.modules.performance_store import PerformanceStore
from src.modules.platform_performance_analyzer import PlatformPerformanceAnalyzer
from src.modules.platform_learning_engine import PlatformLearningEngine


class AutoLearningLoop:

    def __init__(self):
        self.store = PerformanceStore()
        self.analyzer = PlatformPerformanceAnalyzer()
        self.memory = PlatformLearningEngine()

    def run(self):

        records = self.store.load_records()

        if not records:
            return {
                "status": "empty"
            }

        analysis = self.analyzer.analyze(records)

        self.store.save_summary(analysis)

        memory = self.memory.update_memory(analysis)

        return {
            "status": "done",
            "analysis": analysis,
            "memory": memory
        }