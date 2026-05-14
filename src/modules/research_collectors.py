from __future__ import annotations

import asyncio
from typing import Optional

import aiohttp

from src.modules.config_manager import get_config
from src.modules.logger import get_logger
from src.utils.models import RawTrendData, TrendSource
from src.utils.retry import retry_async

logger = get_logger("research_collectors")


class BaseCollector:
    source: TrendSource = TrendSource.MANUAL

    def __init__(self) -> None:
        self.config = get_config()
        self.session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self.session is None or self.session.closed:
            timeout = aiohttp.ClientTimeout(total=30)
            self.session = aiohttp.ClientSession(timeout=timeout)
        return self.session

    async def close(self) -> None:
        if self.session and not self.session.closed:
            await self.session.close()

    async def collect(self) -> list[RawTrendData]:
        raise NotImplementedError


class YouTubeCartoonCollector(BaseCollector):
    source = TrendSource.YOUTUBE

    CARTOON_KEYWORDS = [
        "cartoon",
        "kids",
        "kid",
        "children",
        "child",
        "animation",
        "animated",
        "anime",
        "family",
        "toys",
        "toy",
        "disney",
        "pixar",
        "marvel",
        "spider",
        "superhero",
        "minecraft",
        "roblox",
        "pokemon",
        "sonic",
        "barbie",
        "nursery",
        "learning",
        "fun",
        "game",
        "games",
        "طفل",
        "اطفال",
        "أطفال",
        "كرتون",
        "انمي",
        "أنمي",
        "رسوم",
        "مغامرة",
        "للاطفال",
        "للأطفال",
        "العاب",
        "ألعاب",
    ]

    @retry_async(max_attempts=2, base_delay=3.0)
    async def collect(self) -> list[RawTrendData]:
        trends: list[RawTrendData] = []
        logger.info("Collecting CARTOON trends from YouTube...")

        import os
        api_key = os.environ.get("YOUTUBE_API_KEY", "")

        if not api_key:
            logger.warning("YouTube API key missing")
            return trends

        session = await self._get_session()

        try:
            url = "https://www.googleapis.com/youtube/v3/videos"

            # Entertainment + Film/Animation + People/Blogs
            categories = ["24", "1", "22"]

            for cat in categories:
                params = {
                    "part": "snippet,statistics",
                    "chart": "mostPopular",
                    "regionCode": "EG",
                    "videoCategoryId": cat,
                    "maxResults": 25,
                    "key": api_key,
                }

                async with session.get(url, params=params) as resp:
                    if resp.status != 200:
                        error_text = await resp.text()
                        logger.warning(
                            f"YouTube API returned status {resp.status} "
                            f"for category {cat}: {error_text[:300]}"
                        )
                        continue

                    data = await resp.json()

                    for item in data.get("items", []):
                        snippet = item.get("snippet", {})
                        stats = item.get("statistics", {})

                        title = snippet.get("title", "") or ""
                        description = snippet.get("description", "") or ""
                        tags = snippet.get("tags", []) or []

                        searchable_text = " ".join(
                            [title.lower(), description.lower(), " ".join(t.lower() for t in tags)]
                        )

                        score = 0
                        matched_keywords: list[str] = []

                        for kw in self.CARTOON_KEYWORDS:
                            if kw in searchable_text:
                                matched_keywords.append(kw)
                                score += 1

                        # Bonus signals
                        if any(word in searchable_text for word in ["episode", "ep ", "حلقة", "season", "movie", "film"]):
                            score += 1
                        if any(word in searchable_text for word in ["kids", "children", "family", "اطفال", "أطفال", "للاطفال", "للأطفال"]):
                            score += 1

                        # لو مفيش أي إشارة قوية خالص، سيبه
                        if score < 1:
                            continue

                        view_count = float(stats.get("viewCount", 0) or 0)
                        like_count = float(stats.get("likeCount", 0) or 0)
                        comment_count = float(stats.get("commentCount", 0) or 0)

                        trends.append(
                            RawTrendData(
                                source=TrendSource.YOUTUBE,
                                title=title,
                                description=description[:300],
                                keywords=(tags[:10] if tags else matched_keywords[:10]),
                                volume=view_count,
                                velocity=(like_count + comment_count),
                                region="EG",
                                language=snippet.get("defaultLanguage", "ar") or "ar",
                                url=f"https://youtube.com/watch?v={item.get('id', '')}",
                                raw_data={
                                    "category_id": snippet.get("categoryId", ""),
                                    "channel": snippet.get("channelTitle", ""),
                                    "views": view_count,
                                    "likes": like_count,
                                    "comments": comment_count,
                                    "matched_keywords": matched_keywords,
                                    "match_score": score,
                                },
                            )
                        )

        except Exception as e:
            logger.warning(f"YouTube cartoon collection failed: {e}")

        # ترتيب حسب المشاهدات ثم score
        trends.sort(
            key=lambda t: (
                t.volume,
                float((t.raw_data or {}).get("match_score", 0)),
            ),
            reverse=True,
        )

        logger.info(f"Cartoon trends collected: {len(trends)}")
        return trends


class ResearchCollectorManager:
    def __init__(self) -> None:
        self.collectors = [YouTubeCartoonCollector()]

    async def collect_all(self) -> list[RawTrendData]:
        logger.info("Collecting ONLY cartoon/youth trends...")

        results = await asyncio.gather(
            *[collector.collect() for collector in self.collectors],
            return_exceptions=True,
        )

        all_trends: list[RawTrendData] = []

        for i, result in enumerate(results):
            collector = self.collectors[i]

            if isinstance(result, Exception):
                logger.error(
                    f"Collector {collector.source.value} failed: {result}"
                )
            elif isinstance(result, list):
                all_trends.extend(result)
                logger.info(
                    f"Collector {collector.source.value}: {len(result)} trends"
                )

        for collector in self.collectors:
            await collector.close()

        logger.info(f"Total cartoon trends: {len(all_trends)}")
        return all_trends