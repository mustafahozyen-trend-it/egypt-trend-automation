from __future__ import annotations

from typing import Any


class PlatformPerformanceAnalyzer:

    def analyze(self, records: list[dict[str, Any]]):

        if not records:
            return {"status": "empty"}

        platforms = {}

        for r in records:
            p = r.get("platform")
            metrics = r.get("metrics", {})

            if p not in platforms:
                platforms[p] = {
                    "views": [],
                    "likes": [],
                    "comments": [],
                    "shares": [],
                }

            platforms[p]["views"].append(metrics.get("views", 0))
            platforms[p]["likes"].append(metrics.get("likes", 0))
            platforms[p]["comments"].append(metrics.get("comments", 0))
            platforms[p]["shares"].append(metrics.get("shares", 0))

        result = {}

        for p, data in platforms.items():

            total_views = sum(data["views"])
            total_engagement = sum(data["likes"]) + sum(data["comments"]) + sum(data["shares"])

            score = total_engagement / (total_views + 1)

            result[p] = {
                "performance_score": round(score, 3),
                "total_views": total_views,
            }

        return {
            "status": "ok",
            "platforms": result,
            "recommendations": self._recommend(result),
        }

    def _recommend(self, data):

        if not data:
            return []

        best = max(data.items(), key=lambda x: x[1]["performance_score"])[0]

        return [
            f"ركز على {best}",
            "كرر نفس نوع المحتوى الناجح",
        ]