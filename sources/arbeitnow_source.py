from typing import List

from models.job import RawJob
from services.http_client import http_client
from sources.base_source import JobSourceAdapter
from utils.date_utils import parse_posting_date
from utils.logger import get_logger
from utils.text_utils import strip_html

logger = get_logger("sources.arbeitnow")


class ArbeitnowSource(JobSourceAdapter):
    name = "arbeitnow"
    display_name = "Arbeitnow Public API"

    async def fetch_jobs(self, keywords: List[str], country: str = "India") -> List[RawJob]:
        url = "https://www.arbeitnow.com/api/job-board-api"
        data = await http_client.get_json(url)
        if not isinstance(data, dict) or "data" not in data:
            return []

        results: List[RawJob] = []
        for item in data.get("data", []):
            loc = item.get("location") or "Not Specified"
            is_remote = bool(item.get("remote"))
            if country.lower() == "india" and not is_remote and "india" not in loc.lower():
                continue

            created_raw = str(item.get("created_at") or "")
            posted_at = parse_posting_date(created_raw)
            job_url = item.get("url") or ""

            results.append(
                RawJob(
                    job_id=str(item.get("slug", "")),
                    title=(item.get("title") or "").strip(),
                    company=(item.get("company_name") or "").strip(),
                    location=loc,
                    work_mode="Remote" if is_remote else "Onsite / Hybrid",
                    description=strip_html(item.get("description") or ""),
                    source_platform=self.display_name,
                    source_url=job_url,
                    apply_url=job_url,
                    posted_at=posted_at,
                    posted_raw=created_raw,
                    skills_raw=item.get("tags") or [],
                )
            )
        logger.info(f"Arbeitnow fetched {len(results)} candidate jobs.")
        return results

    async def health_check(self) -> bool:
        data = await http_client.get_json("https://www.arbeitnow.com/api/job-board-api")
        return isinstance(data, dict) and "data" in data
