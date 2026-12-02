"""Shared job normalization, HTML sanitization, and deduplication utilities."""

import hashlib
import html
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

TAG_RE = re.compile(r"<[^>]+>")
WHITESPACE_RE = re.compile(r"\s+")

KNOWN_SKILLS = [
    "python", "typescript", "javascript", "react", "next.js", "nextjs", "fastapi", "django",
    "flask", "postgresql", "postgres", "pgvector", "redis", "celery", "docker", "kubernetes",
    "aws", "gcp", "azure", "terraform", "go", "golang", "rust", "java", "spring", "node.js",
    "graphql", "sql", "nosql", "mongodb", "pytorch", "tensorflow", "langchain", "gemini",
    "playwright", "tailwind", "linux", "ci/cd", "git",
]

INTERNATIONAL_EXPLICIT_PATTERNS = (
    "worldwide",
    "global remote",
    "work from anywhere",
    "anywhere in the world",
    "open to international",
    "visa sponsorship available",
    "relocation and visa",
)


def strip_html(raw_html: str) -> str:
    """Convert HTML job descriptions into clean readable plain text."""
    if not raw_html:
        return ""
    unescaped = html.unescape(raw_html)
    without_tags = TAG_RE.sub(" ", unescaped)
    return WHITESPACE_RE.sub(" ", without_tags).strip()


def compute_dedup_hash(title: str, company_name: str, application_url: str) -> str:
    """Compute stable deduplication hash across job sources."""
    parsed = urlparse((application_url or "").strip().lower())
    normalized_url = f"{parsed.netloc}{parsed.path}".rstrip("/")
    norm_title = WHITESPACE_RE.sub(" ", (title or "").strip().lower())
    norm_company = WHITESPACE_RE.sub(" ", (company_name or "").strip().lower())
    canonical = f"{norm_title}|{norm_company}|{normalized_url}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def extract_basic_skills(text: str) -> List[str]:
    """Deterministically extract common tech stack keywords from description text."""
    lower = f" {(text or '').lower()} "
    found: List[str] = []
    for skill in KNOWN_SKILLS:
        pattern = rf"(?<![a-z0-9]){re.escape(skill)}(?![a-z0-9])"
        if re.search(pattern, lower):
            found.append(skill)
    return found


def detect_international_explicit(text: str) -> bool:
    """Return True ONLY when source text explicitly states worldwide/international eligibility."""
    lower = (text or "").lower()
    return any(marker in lower for marker in INTERNATIONAL_EXPLICIT_PATTERNS)


def infer_country_from_location(location: Optional[str]) -> Optional[str]:
    """Conservatively infer country name from common location formats."""
    if not location:
        return None
    loc = location.lower()
    country_map = {
        "germany": "Germany",
        "berlin": "Germany",
        "munich": "Germany",
        "united states": "United States",
        "usa": "United States",
        "u.s.": "United States",
        "united kingdom": "United Kingdom",
        "uk": "United Kingdom",
        "london": "United Kingdom",
        "canada": "Canada",
        "toronto": "Canada",
        "india": "India",
        "bangalore": "India",
        "bengaluru": "India",
        "netherlands": "Netherlands",
        "amsterdam": "Netherlands",
        "france": "France",
        "paris": "France",
        "australia": "Australia",
        "singapore": "Singapore",
    }
    for key, country in country_map.items():
        if re.search(rf"(?<![a-z]){re.escape(key)}(?![a-z])", loc):
            return country
    return None


@dataclass
class NormalizedJob:
    """Unified job schema produced by every external source adapter."""

    external_id: str
    source: str
    title: str
    company_name: str
    description: str
    application_url: str
    location: Optional[str] = None
    country: Optional[str] = None
    remote_eligible: bool = False
    remote_type: str = "unknown"
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: Optional[str] = None
    salary_text: Optional[str] = None
    employment_type: Optional[str] = None
    experience_level: Optional[str] = None
    posted_at: Optional[datetime] = None
    skills: List[str] = field(default_factory=list)
    international_applicants_explicit: bool = False
    visa_sponsorship_stated: Optional[bool] = None
    raw_payload: Dict[str, Any] = field(default_factory=dict)

    @property
    def dedup_hash(self) -> str:
        return compute_dedup_hash(self.title, self.company_name, self.application_url)


class JobSourceAdapter(ABC):
    """Abstract base class for permitted job discovery integrations."""

    source_name: str

    @abstractmethod
    async def fetch_jobs(
        self,
        *,
        query: str = "",
        location: Optional[str] = None,
        remote_only: bool = False,
        limit: int = 25,
    ) -> List[NormalizedJob]:
        """Fetch and normalize job listings from the external source."""
