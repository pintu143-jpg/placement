import hashlib
import re
from typing import Dict, List, Tuple

from bs4 import BeautifulSoup


def strip_html(html_text: str) -> str:
    if not html_text:
        return ""
    if "<" not in html_text:
        return re.sub(r"\s+", " ", html_text).strip()
    soup = BeautifulSoup(html_text, "lxml")
    text = soup.get_text(separator=" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


def normalize_text(text: str) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def compute_content_hash(company: str, title: str, location: str, description: str) -> str:
    desc_norm = normalize_text(description)[:800]
    payload = f"{normalize_text(company)}|{normalize_text(title)}|{normalize_text(location)}|{desc_norm}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def extract_skills_deterministic(
    text: str, candidate_skills: List[str], aliases: Dict[str, str]
) -> Tuple[List[str], List[str], List[str]]:
    """
    Extracts skills mentioned in job text, then compares against candidate skills.
    Returns (required_skills_found, matched_skills, missing_skills).
    """
    if not text:
        return [], [], []

    lower_text = f" {text.lower()} "
    common_extra_skills = [
        "Docker", "Kubernetes", "AWS", "Azure", "GCP", "PostgreSQL", "GraphQL",
        "Spring Boot", "Django", "Flask", "FastAPI", "Next.js", "Angular",
        "Microservices", "CI/CD", "Linux", "System Design", "Kafka", "Spark",
        "PyTorch", "TensorFlow", "LangChain", "Machine Learning", "Deep Learning",
        "C#", ".NET", "Go", "Golang", "Rust", "Scala", "Terraform",
    ]

    found_required: List[str] = []
    seen_lower = set()

    def _has_skill(term: str) -> bool:
        t = term.lower()
        if t in ("c++", "c#"):
            return t in lower_text
        if t == "git":
            return bool(re.search(r"\bgit\b", lower_text))
        if t == "sql":
            return bool(re.search(r"\bsql\b", lower_text))
        if t == "rag":
            return bool(re.search(r"\brag\b", lower_text)) or "retrieval augmented generation" in lower_text
        escaped = re.escape(t)
        return bool(re.search(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])", lower_text))

    # Check candidate skills & aliases
    for skill in candidate_skills:
        if _has_skill(skill):
            if skill.lower() not in seen_lower:
                found_required.append(skill)
                seen_lower.add(skill.lower())

    for alias, canonical in aliases.items():
        if _has_skill(alias):
            if canonical.lower() not in seen_lower:
                found_required.append(canonical)
                seen_lower.add(canonical.lower())

    for extra in common_extra_skills:
        if _has_skill(extra):
            if extra.lower() not in seen_lower:
                found_required.append(extra)
                seen_lower.add(extra.lower())

    candidate_set = {s.lower() for s in candidate_skills}
    matched = [s for s in found_required if s.lower() in candidate_set]
    missing = [s for s in found_required if s.lower() not in candidate_set]
    return found_required, matched, missing


def parse_salary_from_text(text: str) -> Tuple[str, str, float | None, float | None]:
    """
    Deterministically extracts official salary/stipend if explicitly present in text.
    Returns (display_text, salary_type, min_lpa, max_lpa).
    """
    if not text:
        return "Not Disclosed", "Not Disclosed", None, None

    # LPA pattern: e.g. "8 - 12 LPA", "10 LPA", "6.5 LPA"
    m_lpa = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:[-–to]+\s*(\d+(?:\.\d+)?))?\s*(?:lpa|lakhs?\s*per\s*annum)",
        text,
        re.IGNORECASE,
    )
    if m_lpa:
        v1 = float(m_lpa.group(1))
        v2 = float(m_lpa.group(2)) if m_lpa.group(2) else v1
        if v1 == v2:
            return f"{v1:g} LPA", "Official CTC", v1, v2
        return f"{v1:g}–{v2:g} LPA", "Official CTC", v1, v2

    # INR monthly stipend: e.g. "Rs. 30,000/month", "₹25,000 per month"
    m_stipend = re.search(
        r"(?:rs\.?|inr|₹)\s*([\d,]+)\s*(?:/|\s*per\s*)\s*(?:month|mo)\b",
        text,
        re.IGNORECASE,
    )
    if m_stipend:
        amt = int(m_stipend.group(1).replace(",", ""))
        lpa_eq = round((amt * 12) / 100000.0, 2)
        return f"Rs. {amt:,}/month", "Internship Stipend", lpa_eq, lpa_eq

    return "Not Disclosed", "Not Disclosed", None, None
