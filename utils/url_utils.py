from typing import Tuple
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

# Domains/paths that represent generic job search pages or unverified aggregators
REJECTED_GENERIC_PATTERNS = [
    "linkedin.com/jobs/search",
    "linkedin.com/jobs/view",  # discovery only, must resolve to official apply link unless company-specific
    "naukri.com/jobs-in-",
    "naukri.com/software-developer-jobs",
    "google.com/search",
    "indeed.com/jobs",
    "in.indeed.com/jobs",
    "glassdoor.co.in/Job",
    "glassdoor.com/Job",
    "freshersworld.com/jobs",
]

OFFICIAL_ATS_DOMAINS = [
    "boards.greenhouse.io",
    "job-boards.greenhouse.io",
    "jobs.lever.co",
    "jobs.ashbyhq.com",
    "myworkdayjobs.com",
    "jobs.smartrecruiters.com",
    "careers.smartrecruiters.com",
    "oraclecloud.com",
    "successfactors.com",
    "successfactors.eu",
    "eightfold.ai",
    "icims.com",
    "taleo.net",
    "bamboohr.com",
    "recruitee.com",
    "workable.com",
]

GENERIC_CAREER_HOME_PATHS = {"", "/", "/careers", "/careers/", "/jobs", "/jobs/", "/en/careers", "/in-en/careers"}

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "ref", "referer", "gh_src", "source", "fbclid", "gclid", "trk", "trackingId",
}


def canonicalize_url(url: str) -> str:
    if not url:
        return ""
    url = url.strip()
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        return ""
    query_params = parse_qs(parsed.query, keep_blank_values=False)
    cleaned_params = {
        k: v for k, v in query_params.items() if k.lower() not in TRACKING_PARAMS
    }
    sorted_query = urlencode(sorted(cleaned_params.items()), doseq=True)
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        path,
        "",
        sorted_query,
        "",
    ))


def is_official_ats_domain(url: str) -> bool:
    netloc = urlparse(url).netloc.lower()
    return any(domain in netloc for domain in OFFICIAL_ATS_DOMAINS)


def is_valid_official_apply_url(url: str, company_name: str = "") -> Tuple[bool, str]:
    """
    Validates whether a URL is a direct official application link rather than
    a generic search page, aggregator listing, or generic career homepage.
    """
    if not url or not url.startswith(("http://", "https://")):
        return False, "Missing or invalid HTTP(S) URL"

    lower_url = url.lower()
    for pat in REJECTED_GENERIC_PATTERNS:
        if pat in lower_url:
            return False, f"Generic or aggregator URL rejected: {pat}"

    parsed = urlparse(url)
    path = parsed.path.lower()

    # Reject generic career homepages without a specific job ID or path
    if path in GENERIC_CAREER_HOME_PATHS and not parsed.query:
        return False, "Generic company career homepage rejected (no specific vacancy)"

    # Official ATS platforms with specific job path
    if is_official_ats_domain(url):
        if len(path.strip("/").split("/")) >= 2 or "gh_jid=" in lower_url or "jobid=" in lower_url.replace("_", ""):
            return True, "Verified official ATS vacancy URL"
        if "ashbyhq.com" in parsed.netloc.lower() and len(path.strip("/").split("/")) >= 2:
            return True, "Verified Ashby vacancy URL"
        if "lever.co" in parsed.netloc.lower() and len(path.strip("/").split("/")) >= 2:
            return True, "Verified Lever vacancy URL"
        if "greenhouse.io" in parsed.netloc.lower() and ("/jobs/" in path or "gh_jid" in lower_url):
            return True, "Verified Greenhouse vacancy URL"
        if "myworkdayjobs.com" in parsed.netloc.lower() and "/job/" in path:
            return True, "Verified Workday vacancy URL"
        if "smartrecruiters.com" in parsed.netloc.lower() and len(path.strip("/").split("/")) >= 2:
            return True, "Verified SmartRecruiters vacancy URL"

    # Company's own domain with a specific job path or query parameter
    netloc = parsed.netloc.lower()
    if any(
        kw in path or kw in parsed.query.lower()
        for kw in ["/job/", "/jobs/", "/position/", "/vacancy/", "/opening/", "jobid=", "reqid=", "gh_jid=", "/apply"]
    ):
        # Ensure it's not a known third-party aggregator
        aggregators = ["naukri.com", "indeed.", "glassdoor.", "freshersworld.", "foundit.", "shine.com", "timesjobs.", "monsterindia."]
        if any(agg in netloc for agg in aggregators):
            return False, f"Third-party job board URL rejected: {netloc}"
        return True, "Specific employer career vacancy URL"

    # If company name tokens appear in domain and path is non-trivial
    if company_name:
        tokens = [t.lower() for t in company_name.split() if len(t) > 2]
        if any(t in netloc for t in tokens) and len(path.strip("/")) > 4:
            return True, "Employer domain specific vacancy URL"

    return False, "Could not confirm URL is a direct official vacancy application link"
