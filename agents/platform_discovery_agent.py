import asyncio
from typing import List

from config.settings import get_settings, load_job_roles
from models.job import RawJob
from sources import get_enabled_platform_sources
from utils.logger import get_logger

logger = get_logger("agents.platform_discovery")


class PlatformDiscoveryAgent:
    """Agent 1: Concurrently discovers jobs across all enabled recruitment platforms."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.roles_cfg = load_job_roles()

    def _target_keywords(self) -> List[str]:
        keywords: List[str] = []
        for group in ("software_engineering", "web_development", "artificial_intelligence", "additional_opportunities"):
            keywords.extend(self.roles_cfg.get(group, []))
        return keywords

    async def run(self) -> List[RawJob]:
        sources = get_enabled_platform_sources()
        keywords = self._target_keywords()
        tasks = [src.fetch_jobs(keywords=keywords, country=self.settings.COUNTRY) for src in sources]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        discovered: List[RawJob] = []
        for src, res in zip(sources, results):
            if isinstance(res, Exception):
                logger.warning(f"Source '{src.name}' failed safely: {res}")
                continue
            if isinstance(res, list):
                discovered.extend(res)

        logger.info(f"PlatformDiscoveryAgent discovered {len(discovered)} raw jobs across {len(sources)} sources.")
        return discovered
