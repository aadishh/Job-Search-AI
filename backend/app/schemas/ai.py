"""Strict Pydantic schemas for validating structured Gemini JSON responses."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class ParsedExperience(BaseModel):
    company_name: str
    job_title: str
    location: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_current: bool = False
    description: Optional[str] = None
    achievements: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)


class ParsedEducation(BaseModel):
    institution: str
    degree: str
    field_of_study: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    grade: Optional[str] = None


class ParsedProject(BaseModel):
    name: str
    description: Optional[str] = None
    url: Optional[str] = None
    technologies: List[str] = Field(default_factory=list)
    highlights: List[str] = Field(default_factory=list)


class ParsedCertification(BaseModel):
    name: str
    issuing_organization: Optional[str] = None
    issue_date: Optional[str] = None
    credential_id: Optional[str] = None


class ParsedResumeSchema(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    headline: Optional[str] = None
    summary: Optional[str] = None
    years_of_experience: Optional[float] = None
    technical_skills: List[str] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    experiences: List[ParsedExperience] = Field(default_factory=list)
    education: List[ParsedEducation] = Field(default_factory=list)
    projects: List[ParsedProject] = Field(default_factory=list)
    certifications: List[ParsedCertification] = Field(default_factory=list)


class JobAnalysisSchema(BaseModel):
    job_title: str
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    min_years_experience: Optional[float] = None
    experience_level: Optional[str] = None
    responsibilities: List[str] = Field(default_factory=list)
    education_requirements: List[str] = Field(default_factory=list)
    location_restrictions: List[str] = Field(default_factory=list)
    remote_eligibility: Literal["remote", "hybrid", "onsite", "unknown"] = "unknown"
    visa_sponsorship_stated: Optional[bool] = None
    international_applicants_explicit: bool = False
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: Optional[str] = None
    important_keywords: List[str] = Field(default_factory=list)
    summary: Optional[str] = None


class SemanticMatchOutputSchema(BaseModel):
    semantic_alignment_score: float = Field(..., ge=0.0, le=100.0)
    reasons: List[str] = Field(default_factory=list)
    improvement_suggestions: List[str] = Field(default_factory=list)
    analysis_notes: str = ""


class CustomizedResumeContentSchema(BaseModel):
    professional_summary: str
    highlighted_skills: List[str] = Field(default_factory=list)
    tailored_experiences: List[ParsedExperience] = Field(default_factory=list)
    relevant_projects: List[ParsedProject] = Field(default_factory=list)
    education: List[ParsedEducation] = Field(default_factory=list)
    certifications: List[ParsedCertification] = Field(default_factory=list)
    ats_keywords_matched: List[str] = Field(default_factory=list)
    customization_notes: str = ""


class CoverLetterOutputSchema(BaseModel):
    subject_line: str = ""
    content: str
    key_talking_points: List[str] = Field(default_factory=list)


class CareerAssistantResponseSchema(BaseModel):
    answer: str
    suggested_actions: List[str] = Field(default_factory=list)
    referenced_job_ids: List[str] = Field(default_factory=list)
