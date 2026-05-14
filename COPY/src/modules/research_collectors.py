"""Research collectors for trend data from multiple sources.

Collects trend data from Google Trends, Twitter/X, TikTok,
YouTube, Instagram, and news sources focused on Egypt.
"""

from __future__ import annotations

import asyncio
import re
from datetime import datetime
from typing import Any, Optional

import aiohttp

from src.modules.config_manager import get_config
from src.modules.logger import get_logger
from src.utils.models import RawTrendData, TrendSource
from src.utils.retry import retry_async

logger = get_logger("research_collectors")


class BaseCollector:
    """Base class for trend data collectors."""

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


class GoogleTrendsCollector(BaseCollector):
    """Collects trending topics from Google Trends for Egypt.

    Uses the unofficial Google Trends RSS/API endpoints and
    optionally SerpAPI for enhanced data.
    """

    source = TrendSource.GOOGLE_TRENDS

    DAILY_TRENDS_URL = "https://trends.google.com/trending/rss?geo=EG"
    REALTIME_TRENDS_URL = (
        "https://trends.google.com/trends/api/realtimetrends"
        "?hl=ar&tz=-120&cat=all&fi=0&fs=0&geo=EG&ri=300&rs=20&sort=0"
    )

    @retry_async(max_attempts=3, base_delay=5.0)
    async def collect(self) -> list[RawTrendData]:
        """Collect trending searches from Google Trends for Egypt."""
        trends: list[RawTrendData] = []
        logger.info("Collecting Google Trends data for Egypt...")

        try:
            # Try SerpAPI first if key is available
            serpapi_key = self.config.get("SERPAPI_KEY") or ""
            if not serpapi_key:
                # Try env var directly
                import os
                serpapi_key = os.environ.get("SERPAPI_KEY", "")

            if serpapi_key:
                trends.extend(await self._collect_via_serpapi(serpapi_key))
            else:
                trends.extend(await self._collect_via_rss())

        except Exception as e:
            logger.error(f"Google Trends collection failed: {e}")
            # Return whatever we have
            pass

        logger.info(f"Google Trends: collected {len(trends)} trends")
        return trends

    async def _collect_via_serpapi(self, api_key: str) -> list[RawTrendData]:
        """Collect trends using SerpAPI Google Trends endpoint."""
        trends = []
        session = await self._get_session()

        for lang in ["ar", "en"]:
            url = "https://serpapi.com/search.json"
            params = {
                "engine": "google_trends_trending_now",
                "frequency": "daily",
                "geo": "EG",
                "hl": lang,
                "api_key": api_key,
            }

            try:
                async with session.get(url, params=params) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        daily_searches = data.get("daily_searches", [])
                        for day in daily_searches:
                            for search in day.get("searches", []):
                                title = search.get("query", "")
                                if not title:
                                    continue
                                trends.append(
                                    RawTrendData(
                                        source=TrendSource.GOOGLE_TRENDS,
                                        title=title,
                                        description=search.get("snippet", ""),
                                        keywords=[
                                            q.get("query", "")
                                            for q in search.get("related_queries", [])
                                        ],
                                        volume=float(
                                            search.get("search_volume", "0")
                                            .replace(",", "")
                                            .replace("+", "")
                                            or 0
                                        ),
                                        region="EG",
                                        language=lang,
                                        url=search.get("link", ""),
                                        raw_data=search,
                                    )
                                )
            except Exception as e:
                logger.warning(f"SerpAPI collection ({lang}) failed: {e}")

        return trends

    async def _collect_via_rss(self) -> list[RawTrendData]:
        """Collect trends from Google Trends RSS feed."""
        trends = []
        session = await self._get_session()

        try:
            async with session.get(self.DAILY_TRENDS_URL) as resp:
                if resp.status == 200:
                    text = await resp.text()
                    # Simple XML parsing for RSS
                    items = re.findall(
                        r"<item>.*?<title>(.*?)</title>.*?"
                        r"<ht:approx_traffic>(.*?)</ht:approx_traffic>.*?</item>",
                        text,
                        re.DOTALL,
                    )
                    for title, traffic in items:
                        title = title.strip()
                        volume = float(
                            traffic.replace(",", "")
                            .replace("+", "")
                            .replace("K", "000")
                            .replace("M", "000000")
                            or 0
                        )
                        trends.append(
                            RawTrendData(
                                source=TrendSource.GOOGLE_TRENDS,
                                title=title,
                                description=f"Trending on Google with ~{traffic} searches",
                                volume=volume,
                                region="EG",
                                language="ar",
                            )
                        )
        except Exception as e:
            logger.warning(f"RSS collection failed: {e}")

        return trends


class TwitterCollector(BaseCollector):
    """Collects trending topics from Twitter/X for Egypt.

    Uses Twitter API v2 when bearer token is available,
    with fallback to web scraping.
    """

    source = TrendSource.TWITTER

    # Egypt WOEID for Twitter trends
    EGYPT_WOEID = 23424802

    @retry_async(max_attempts=2, base_delay=3.0)
    async def collect(self) -> list[RawTrendData]:
        """Collect trending topics from Twitter/X."""
        trends: list[RawTrendData] = []
        logger.info("Collecting Twitter/X trends for Egypt...")

        import os
        bearer_token = os.environ.get("TWITTER_BEARER_TOKEN", "")

        if bearer_token:
            trends.extend(await self._collect_via_api(bearer_token))
        else:
            logger.warning(
                "Twitter bearer token not configured. "
                "Skipping Twitter trends collection."
            )

        logger.info(f"Twitter/X: collected {len(trends)} trends")
        return trends

    async def _collect_via_api(self, bearer_token: str) -> list[RawTrendData]:
        """Collect trends using Twitter API v2."""
        trends = []
        session = await self._get_session()

        headers = {"Authorization": f"Bearer {bearer_token}"}

        # Get trends for Egypt (WOEID: 23424802)
        url = f"https://api.twitter.com/1.1/trends/place.json?id={self.EGYPT_WOEID}"

        try:
            async with session.get(url, headers=headers) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data and isinstance(data, list):
                        for trend_item in data[0].get("trends", []):
                            name = trend_item.get("name", "")
                            if not name:
                                continue
                            volume = trend_item.get("tweet_volume") or 0
                            trends.append(
                                RawTrendData(
                                    source=TrendSource.TWITTER,
                                    title=name.lstrip("#"),
                                    description=f"Trending on Twitter/X in Egypt",
                                    keywords=[name],
                                    volume=float(volume),
                                    region="EG",
                                    language="ar",
                                    url=trend_item.get("url", ""),
                                    raw_data=trend_item,
                                )
                            )
                elif resp.status == 429:
                    logger.warning("Twitter API rate limited")
                else:
                    logger.warning(f"Twitter API returned status {resp.status}")
        except Exception as e:
            logger.warning(f"Twitter API collection failed: {e}")

        return trends


class TikTokCollector(BaseCollector):
    """Collects trending content signals from TikTok.

    Note: TikTok's official Research API is limited.
    Uses publicly available trending page data.
    """

    source = TrendSource.TIKTOK

    @retry_async(max_attempts=2, base_delay=3.0)
    async def collect(self) -> list[RawTrendData]:
        """Collect trending topics from TikTok."""
        trends: list[RawTrendData] = []
        logger.info("Collecting TikTok trend signals...")

        try:
            # TikTok Creative Center trending hashtags (public endpoint)
            session = await self._get_session()
            url = (
                "https://ads.tiktok.com/creative_radar_api/v1/popular_trend/hashtag/list"
                "?period=7&country_code=EG&page=1&limit=20&sort_by=popular"
            )

            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36"
                ),
                "Accept": "application/json",
            }

            async with session.get(url, headers=headers) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    hashtag_list = (
                        data.get("data", {}).get("list", [])
                        if isinstance(data.get("data"), dict)
                        else []
                    )

                    for item in hashtag_list:
                        name = item.get("hashtag_name", "")
                        if not name:
                            continue
                        trends.append(
                            RawTrendData(
                                source=TrendSource.TIKTOK,
                                title=name,
                                description=f"Trending hashtag on TikTok in Egypt",
                                keywords=[name],
                                volume=float(item.get("publish_cnt", 0)),
                                velocity=float(item.get("trend_value", 0)),
                                region="EG",
                                language="ar",
                                raw_data=item,
                            )
                        )
                else:
                    logger.warning(
                        f"TikTok Creative Center returned status {resp.status}"
                    )
        except Exception as e:
            logger.warning(f"TikTok collection failed: {e}")

        logger.info(f"TikTok: collected {len(trends)} trends")
        return trends


class YouTubeCollector(BaseCollector):
    """Collects trending videos from YouTube for Egypt."""

    source = TrendSource.YOUTUBE

    @retry_async(max_attempts=2, base_delay=3.0)
    async def collect(self) -> list[RawTrendData]:
        """Collect trending topics from YouTube."""
        trends: list[RawTrendData] = []
        logger.info("Collecting YouTube trends for Egypt...")

        import os
        api_key = os.environ.get("YOUTUBE_API_KEY", "")

        if not api_key:
            logger.warning(
                "YouTube API key not configured. Skipping YouTube collection."
            )
            return trends

        session = await self._get_session()

        try:
            url = "https://www.googleapis.com/youtube/v3/videos"
            params = {
                "part": "snippet,statistics",
                "chart": "mostPopular",
                "regionCode": "EG",
                "maxResults": 20,
                "key": api_key,
            }

            async with session.get(url, params=params) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for item in data.get("items", []):
                        snippet = item.get("snippet", {})
                        stats = item.get("statistics", {})
                        title = snippet.get("title", "")
                        if not title:
                            continue

                        view_count = float(stats.get("viewCount", 0))
                        trends.append(
                            RawTrendData(
                                source=TrendSource.YOUTUBE,
                                title=title,
                                description=snippet.get("description", "")[:300],
                                keywords=snippet.get("tags", [])[:10],
                                volume=view_count,
                                region="EG",
                                language=snippet.get("defaultLanguage", "ar"),
                                url=f"https://youtube.com/watch?v={item.get('id', '')}",
                                raw_data={
                                    "channel": snippet.get("channelTitle", ""),
                                    "category_id": snippet.get("categoryId", ""),
                                    "views": view_count,
                                    "likes": float(stats.get("likeCount", 0)),
                                    "comments": float(stats.get("commentCount", 0)),
                                },
                            )
                        )
                else:
                    logger.warning(f"YouTube API returned status {resp.status}")
        except Exception as e:
            logger.warning(f"YouTube collection failed: {e}")

        logger.info(f"YouTube: collected {len(trends)} trends")
        return trends


class NewsCollector(BaseCollector):
    """Collects trending news topics relevant to Egypt.

    Uses Google News RSS and other news aggregators.
    """

    source = TrendSource.NEWS

    NEWS_FEEDS = [
        ("https://news.google.com/rss/search?q=egypt+trending&hl=en&gl=EG&ceid=EG:en", "en"),
        ("https://news.google.com/rss/search?q=%D9%85%D8%B5%D8%B1+%D8%AA%D8%B1%D9%86%D8%AF&hl=ar&gl=EG&ceid=EG:ar", "ar"),
        ("https://news.google.com/rss/topics/CAAqKggKIiRDQkFTRlFvSUwyMHZNRFZxYUdjU0JXRnlMVVZIR2dKRlJ5Z0FQAQ?hl=ar&gl=EG&ceid=EG:ar", "ar"),
    ]

    @retry_async(max_attempts=2, base_delay=3.0)
    async def collect(self) -> list[RawTrendData]:
        """Collect trending news for Egypt."""
        trends: list[RawTrendData] = []
        logger.info("Collecting news trends for Egypt...")

        session = await self._get_session()
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36"
            ),
        }

        for feed_url, lang in self.NEWS_FEEDS:
            try:
                async with session.get(feed_url, headers=headers) as resp:
                    if resp.status == 200:
                        text = await resp.text()
                        # Parse RSS items
                        items = re.findall(
                            r"<item>.*?<title>(.*?)</title>.*?"
                            r"(?:<description>(.*?)</description>)?.*?</item>",
                            text,
                            re.DOTALL,
                        )
                        for title, desc in items[:10]:
                            # Clean HTML entities
                            title = (
                                title.replace("&amp;", "&")
                                .replace("&lt;", "<")
                                .replace("&gt;", ">")
                                .replace("&#39;", "'")
                                .strip()
                            )
                            desc = re.sub(r"<[^>]+>", "", desc).strip() if desc else ""

                            if not title:
                                continue

                            trends.append(
                                RawTrendData(
                                    source=TrendSource.NEWS,
                                    title=title,
                                    description=desc[:300],
                                    region="EG",
                                    language=lang,
                                    url=feed_url,
                                )
                            )
            except Exception as e:
                logger.warning(f"News feed collection failed ({lang}): {e}")

        logger.info(f"News: collected {len(trends)} trends")
        return trends


class ResearchCollectorManager:
    """Orchestrates all trend data collectors.

    Runs all enabled collectors concurrently and aggregates results.
    """

    def __init__(self) -> None:
        self.config = get_config()
        self.collectors: list[BaseCollector] = []
        self._initialize_collectors()

    def _initialize_collectors(self) -> None:
        """Set up enabled collectors based on config."""
        sources_config = self.config.get_section("trend_collection").get("sources", {})

        collector_map: dict[str, type[BaseCollector]] = {
            "google_trends": GoogleTrendsCollector,
            "twitter": TwitterCollector,
            "tiktok": TikTokCollector,
            "youtube": YouTubeCollector,
            "news": NewsCollector,
        }

        for source_name, collector_class in collector_map.items():
            if sources_config.get(source_name, True):
                self.collectors.append(collector_class())
                logger.info(f"Enabled collector: {source_name}")

    async def collect_all(self) -> list[RawTrendData]:
        """Run all collectors concurrently and return aggregated results.

        Returns:
            List of raw trend data from all sources.
        """
        logger.info(f"Starting collection from {len(self.collectors)} sources...")

        # Run all collectors concurrently
        tasks = [collector.collect() for collector in self.collectors]
        results = await asyncio.gather(*tasks, return_exceptions=True)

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

        logger.info(f"Total raw trends collected: {len(all_trends)}")

        # Close all sessions
        for collector in self.collectors:
            await collector.close()

        return all_trends
