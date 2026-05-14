from __future__ import annotations


class LearningReportBuilder:

    def build(self, result):

        if result.get("status") == "empty":
            return "لا يوجد بيانات"

        analysis = result.get("analysis", {})
        platforms = analysis.get("platforms", {})

        text = "📊 التقرير:\n\n"

        for p, data in platforms.items():
            text += f"{p}: score={data.get('performance_score')}\n"

        return text