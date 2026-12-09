from datetime import datetime, timedelta, timezone

from agents.eligibility_agent import EligibilityVerificationAgent
from agents.freshness_agent import FreshnessVerificationAgent
from agents.salary_company_agent import SalaryAndCompanyAgent
from models.job import RawJob
from services.gemini_service import GeminiService


def _make_job(**kwargs) -> RawJob:
    defaults = {
        "job_id": "12345",
        "title": "Software Engineer",
        "company": "Razorpay",
        "location": "Bangalore, India",
        "description": "Looking for MCA / B.Tech freshers with Python, React.js, Node.js, SQL, REST APIs, Git.",
        "source_platform": "Greenhouse Public Boards",
        "source_url": "https://boards.greenhouse.io/razorpay/jobs/12345",
        "apply_url": "https://boards.greenhouse.io/razorpay/jobs/12345",
    }
    defaults.update(kwargs)
    return RawJob(**defaults)


def test_freshness_12h_48h_71h_accept_and_73h_unknown_reject():
    agent = FreshnessVerificationAgent()
    ref = datetime(2026, 12, 9, 12, 0, 0, tzinfo=timezone.utc)

    assert agent.evaluate(_make_job(posted_at=ref - timedelta(hours=12)), reference_utc=ref).is_fresh is True
    assert agent.evaluate(_make_job(posted_at=ref - timedelta(hours=12)), reference_utc=ref).priority_tier == 1

    assert agent.evaluate(_make_job(posted_at=ref - timedelta(hours=48)), reference_utc=ref).is_fresh is True
    assert agent.evaluate(_make_job(posted_at=ref - timedelta(hours=48)), reference_utc=ref).priority_tier == 2

    assert agent.evaluate(_make_job(posted_at=ref - timedelta(hours=71)), reference_utc=ref).is_fresh is True
    assert agent.evaluate(_make_job(posted_at=ref - timedelta(hours=71)), reference_utc=ref).priority_tier == 3

    res_73 = agent.evaluate(_make_job(posted_at=ref - timedelta(hours=73)), reference_utc=ref)
    assert res_73.is_fresh is False

    res_unknown = agent.evaluate(_make_job(posted_at=None, posted_raw=""), reference_utc=ref)
    assert res_unknown.is_fresh is False


def test_eligibility_mca_fresher_accept_and_experienced_reject():
    agent = EligibilityVerificationAgent(gemini=GeminiService(api_key=""))

    ok_job = _make_job(
        title="Software Engineer - Fresher",
        description="MCA / BCA / B.Tech 2024/2025 graduates. 0-1 years experience. Skills: Python, Java, SQL, React.js.",
    )
    res_ok = agent.evaluate(ok_job, use_ai=False)
    assert res_ok.is_eligible is True
    assert res_ok.mca_eligible is True
    assert "Python" in res_ok.matched_skills

    less_than_1_job = _make_job(
        title="Associate Software Engineer",
        description="Freshers or candidates with < 1 year of experience in Python and SQL.",
    )
    assert agent.evaluate(less_than_1_job, use_ai=False).is_eligible is True

    exp1_job = _make_job(
        title="Software Engineer",
        description="Requires 1+ years of experience in backend systems.",
    )
    assert agent.evaluate(exp1_job, use_ai=False).is_eligible is False

    exp2_job = _make_job(
        title="Software Engineer",
        description="Requires 2+ years of experience in backend systems.",
    )
    assert agent.evaluate(exp2_job, use_ai=False).is_eligible is False

    exp5_job = _make_job(
        title="Software Engineer",
        description="Requires minimum 5 years of experience in backend systems.",
    )
    res_5yr = agent.evaluate(exp5_job, use_ai=False)
    assert res_5yr.is_eligible is False

    senior_job = _make_job(title="Senior Software Engineer", description="Python and Java")
    assert agent.evaluate(senior_job, use_ai=False).is_eligible is False


def test_salary_extraction_and_unsupported_not_disclosed():
    agent = SalaryAndCompanyAgent(gemini=GeminiService(api_key=""))

    job_with_lpa = _make_job(description="Official CTC: 10 - 14 LPA for freshers.")
    sal1, _ = agent.evaluate(job_with_lpa)
    assert "10–14 LPA" in sal1.display_text
    assert sal1.min_lpa == 10.0

    job_with_stipend = _make_job(description="Internship Stipend: Rs. 35,000/month.")
    sal2, _ = agent.evaluate(job_with_stipend)
    assert "35,000/month" in sal2.display_text

    job_no_salary = _make_job(description="Great opportunity for Python developers.")
    sal3, _ = agent.evaluate(job_no_salary)
    assert sal3.display_text == "Not Disclosed"
