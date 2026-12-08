from typing import List

from models.job import RawJob
from services.http_client import http_client
from sources.base_source import JobSourceAdapter
from utils.date_utils import parse_posting_date
from utils.logger import get_logger
from utils.text_utils import strip_html

logger = get_logger("sources.remotive")


class RemotiveSource(JobSourceAdapter):
    name = "remotive"
    display_name = "Remotive Public API"

    async def fetch_jobs(self, keywords: List[str], country: str = "India") -> List[RawJob]:
        url = "https://remotive.com/api/remote-jobs"
        data = await http_client.get_json(url, params={"category": "software-dev", "limit": 50})
        if not isinstance(data, dict) or "jobs" not in data:
            return []

        results: List[RawJob] = []
        for item in data.get("jobs", []):
            loc = item.get("candidate_required_location") or "Worldwide"
            if country.lower() == "india" and not any(
                k in loc.lower() for k in ["india", "worldwide", "anywhere", "apac", "asia"]
            ):
                continue

            pub_raw = item.get("publication_date") or ""
            posted_at = parse_posting_date(pub_raw)
            job_url = item.get("url") or ""

            results.append(
                RawJob(
                    job_id=str(item.get("id", "")),
                    title=(item.get("title") or "").strip(),
                    company=(item.get("company_name") or "").strip(),
                    location=loc,
                    work_mode="Remote",
                    job_type=item.get("job_type") or "Full-Time",
                    description=strip_html(item.get("description") or ""),
                    source_platform=self.display_name,
                    source_url=job_url,
                    apply_url=job_url,
                    posted_at=posted_at,
                    posted_raw=pub_raw,
                    salary_raw=item.get("salary") or "",
                )
            )
        logger.info(f"Remotive fetched {len(results)} candidate jobs.")
        return results

    async def health_check(self) -> bool:
        data = await http_client.get_json("https://remotive.com/api/remote-jobs?limit=1")
        return isinstance(data, dict) and "jobs" in data
