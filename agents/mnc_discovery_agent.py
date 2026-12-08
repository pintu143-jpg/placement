from typing import List

from config.settings import get_settings, load_job_roles
from models.job import RawJob
from sources import get_mnc_source
from utils.logger import get_logger

logger = get_logger("agents.mnc_discovery")


class MNCDiscoveryAgent:
    """Agent 2: Monitors official MNC career portals independently of third-party boards."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.roles_cfg = load_job_roles()

    async def run(self) -> List[RawJob]:
        mnc_source = get_mnc_source()
        keywords = self.roles_cfg.get("software_engineering", []) + self.roles_cfg.get("artificial_intelligence", [])
        try:
            jobs = await mnc_source.fetch_jobs(keywords=keywords, country=self.settings.COUNTRY)
            logger.info(f"MNCDiscoveryAgent discovered {len(jobs)} direct MNC jobs.")
            return jobs
        except Exception as exc:
            logger.warning(f"MNCDiscoveryAgent encountered an error: {exc}")
            return []
