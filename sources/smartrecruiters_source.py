import asyncio
from typing import List

from config.settings import load_companies
from models.job import RawJob
from services.http_client import http_client
from sources.base_source import JobSourceAdapter
from utils.date_utils import parse_posting_date
from utils.logger import get_logger
from utils.text_utils import strip_html

logger = get_logger("sources.smartrecruiters")


class SmartRecruitersSource(JobSourceAdapter):
    name = "smartrecruiters"
    display_name = "SmartRecruiters Public API"

    async def _fetch_company(self, company: str, slug: str, country: str) -> List[RawJob]:
        url = f"https://api.smartrecruiters.com/v1/companies/{slug}/postings"
        data = await http_client.get_json(url, params={"limit": 50})
        if not isinstance(data, dict) or "content" not in data:
            return []

        results: List[RawJob] = []
        for item in data.get("content", []):
            loc_obj = item.get("location") or {}
            loc_parts = [loc_obj.get("city", ""), loc_obj.get("region", ""), loc_obj.get("country", "")]
            loc = ", ".join(p for p in loc_parts if p) or "Not Specified"
            if country.lower() == "india" and "india" not in loc.lower() and not loc_obj.get("remote"):
                continue

            posting_id = str(item.get("id", ""))
            released_raw = item.get("releasedDate") or ""
            posted_at = parse_posting_date(released_raw)
            apply_url = f"https://jobs.smartrecruiters.com/{slug}/{posting_id}" if posting_id else ""

            # Fetch posting detail for description if needed
            desc = ""
            if posting_id:
                detail = await http_client.get_json(f"{url}/{posting_id}")
                if isinstance(detail, dict):
                    sections = (detail.get("jobAd") or {}).get("sections") or {}
                    parts = [
                        (sections.get("jobDescription") or {}).get("text", ""),
                        (sections.get("qualifications") or {}).get("text", ""),
                    ]
                    desc = strip_html(" ".join(parts))

            results.append(
                RawJob(
                    job_id=posting_id,
                    title=(item.get("name") or "").strip(),
                    company=company,
                    location=loc,
                    work_mode="Remote" if loc_obj.get("remote") else "Onsite / Hybrid",
                    job_type=(item.get("typeOfEmployment") or {}).get("label", "Full-Time"),
                    description=desc,
                    source_platform=self.display_name,
                    source_url=apply_url,
                    apply_url=apply_url,
                    posted_at=posted_at,
                    posted_raw=released_raw,
                    is_mnc_direct=True,
                )
            )
        return results

    async def fetch_jobs(self, keywords: List[str], country: str = "India") -> List[RawJob]:
        companies_cfg = load_companies()
        boards = companies_cfg.get("public_ats_boards", {}).get("smartrecruiters", [])
        tasks = [self._fetch_company(b["company"], b["slug"], country) for b in boards]
        batches = await asyncio.gather(*tasks, return_exceptions=True)
        jobs: List[RawJob] = []
        for batch in batches:
            if isinstance(batch, list):
                jobs.extend(batch)
        logger.info(f"SmartRecruiters fetched {len(jobs)} candidate jobs across {len(boards)} boards.")
        return jobs

    async def health_check(self) -> bool:
        data = await http_client.get_json("https://api.smartrecruiters.com/v1/companies/Visa/postings?limit=1")
        return isinstance(data, dict) and "content" in data
