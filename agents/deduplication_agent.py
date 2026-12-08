from typing import List, Set, Tuple

from models.job import RawJob, VerifiedJob
from services.database import DatabaseService
from utils.logger import get_logger
from utils.text_utils import compute_content_hash
from utils.url_utils import canonicalize_url

logger = get_logger("agents.deduplication")


class DuplicateDetectionAgent:
    """
    Agent 8: Prevents duplicate job processing and duplicate notifications
    using company name, official job ID, canonical URL, and SHA-256 content hash.
    """

    def __init__(self, db: DatabaseService) -> None:
        self.db = db

    def deduplicate_raw_batch(self, jobs: List[RawJob]) -> Tuple[List[RawJob], int]:
        unique: List[RawJob] = []
        seen_hashes: Set[str] = set()
        seen_urls: Set[str] = set()
        seen_company_ids: Set[str] = set()
        removed = 0

        for job in jobs:
            c_url = canonicalize_url(job.apply_url or job.source_url)
            c_hash = compute_content_hash(job.company, job.title, job.location, job.description)
            comp_id = f"{job.company.strip().lower()}:{job.job_id.strip()}" if job.job_id else ""

            if c_hash in seen_hashes or (c_url and c_url in seen_urls) or (comp_id and comp_id in seen_company_ids):
                removed += 1
                continue

            seen_hashes.add(c_hash)
            if c_url:
                seen_urls.add(c_url)
            if comp_id:
                seen_company_ids.add(comp_id)
            unique.append(job)

        logger.info(f"In-batch deduplication: kept {len(unique)}, removed {removed} duplicates.")
        return unique, removed

    def filter_previously_sent(self, jobs: List[VerifiedJob]) -> Tuple[List[VerifiedJob], int]:
        fresh_unique: List[VerifiedJob] = []
        removed = 0
        for job in jobs:
            official_id = job.verification.official_job_id or job.raw.job_id or ""
            if self.db.is_duplicate_sent(
                content_hash=job.content_hash,
                canonical_url=job.canonical_url,
                company=job.raw.company,
                official_job_id=official_id,
            ):
                removed += 1
                continue
            fresh_unique.append(job)

        logger.info(f"Permanent history check: kept {len(fresh_unique)}, removed {removed} already-sent jobs.")
        return fresh_unique, removed
