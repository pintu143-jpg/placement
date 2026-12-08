from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlparse

from config.settings import get_settings, load_companies
from models.job import CompanyInfo, RawJob, SalaryInfo
from services.database import DatabaseService
from services.gemini_service import GeminiService
from utils.logger import get_logger
from utils.text_utils import parse_salary_from_text

logger = get_logger("agents.salary_company")


class SalaryAndCompanyAgent:
    """
    Agent 7: Extracts official CTC/stipend or credible cached salary data in LPA,
    and builds verified company metadata. Never fabricates unsupported salary.
    """

    def __init__(self, db: Optional[DatabaseService] = None, gemini: Optional[GeminiService] = None) -> None:
        self.settings = get_settings()
        self.db = db
        self.gemini = gemini or GeminiService()
        self.companies_cfg = load_companies()
        self._company_lookup = self._build_company_lookup()

    def _build_company_lookup(self) -> Dict[str, Dict[str, Any]]:
        lookup: Dict[str, Dict[str, Any]] = {}
        for category, items in self.companies_cfg.get("categories", {}).items():
            for item in items:
                lookup[item["name"].lower()] = {**item, "category": category}
        return lookup

    def research_company(self, job: RawJob) -> CompanyInfo:
        name = job.company.strip()
        entry = self._company_lookup.get(name.lower())

        career_url = entry.get("career_url", "") if entry else ""
        reputation = float(entry.get("reputation_score", 7.0)) if entry else 7.0
        is_mnc = entry is not None or job.is_mnc_direct

        website = ""
        if career_url:
            parsed = urlparse(career_url)
            if parsed.scheme and parsed.netloc:
                website = f"{parsed.scheme}://{parsed.netloc}"

        category_label = {
            "product_based": "Product-Based Technology",
            "indian_product_startups": "Indian Product & Tech Startup",
            "banking_fintech": "Banking & FinTech",
            "it_services_consulting": "IT Services & Consulting",
        }.get(entry.get("category", "") if entry else "", "Technology")

        desc = f"{name} is a {category_label} organization."
        if entry:
            desc = f"{name} is a leading {category_label} company with an active engineering presence."

        return CompanyInfo(
            name=name,
            website=website or job.source_url,
            career_page=career_url or job.apply_url or job.source_url,
            industry=category_label,
            description=desc,
            reputation_score=reputation,
            is_mnc_or_reputed=is_mnc,
        )

    def research_salary(self, job: RawJob) -> SalaryInfo:
        # 1. Check official job text first
        combined = f"{job.salary_raw}\n{job.description}"
        display, s_type, min_lpa, max_lpa = parse_salary_from_text(combined)
        if s_type != "Not Disclosed":
            return SalaryInfo(
                display_text=display,
                salary_type=s_type,
                min_lpa=min_lpa,
                max_lpa=max_lpa,
                source_url=job.apply_url or job.source_url,
                source_name="Official Job Posting",
            )

        # 2. Check MongoDB salary_cache if available
        cache_key = f"{job.company.strip().lower()}|{job.title.strip().lower()}"
        if self.db:
            cached = self.db.get_cached_salary(cache_key)
            if cached and cached.get("source_url"):
                return SalaryInfo(
                    display_text=cached.get("display_text", "Not Disclosed"),
                    salary_type=cached.get("salary_type", "Estimated"),
                    min_lpa=cached.get("min_lpa"),
                    max_lpa=cached.get("max_lpa"),
                    source_url=cached.get("source_url", ""),
                    source_name=cached.get("source_name", "Verified Compensation Cache"),
                )

        # 3. Never fabricate unsupported salary estimates
        return SalaryInfo(
            display_text="Not Disclosed",
            salary_type="Not Disclosed",
            min_lpa=None,
            max_lpa=None,
            source_url="",
            source_name="",
        )

    def evaluate(self, job: RawJob) -> Tuple[SalaryInfo, CompanyInfo]:
        salary = self.research_salary(job)
        company = self.research_company(job)
        return salary, company
