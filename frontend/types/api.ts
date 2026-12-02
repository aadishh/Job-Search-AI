export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface AuthResponse {
  user: User;
  tokens: TokenResponse;
}

export interface ProjectItem {
  name: string;
  description?: string | null;
  url?: string | null;
  technologies: string[];
  highlights: string[];
}

export interface UserProfile {
  id: string;
  user_id: string;
  full_name: string;
  email: string;
  phone?: string | null;
  location?: string | null;
  linkedin_url?: string | null;
  github_url?: string | null;
  portfolio_url?: string | null;
  headline?: string | null;
  summary?: string | null;
  current_job_title?: string | null;
  years_of_experience: number;
  preferred_countries: string[];
  preferred_locations: string[];
  work_mode_preference: "remote" | "hybrid" | "onsite" | "flexible";
  expected_salary_min?: number | null;
  expected_salary_max?: number | null;
  salary_currency: string;
  preferred_job_roles: string[];
  notice_period_days?: number | null;
  availability_date?: string | null;
  work_authorization?: string | null;
  requires_visa_sponsorship: boolean;
  projects: ProjectItem[];
  updated_at: string;
}

export interface UserSkill {
  id: string;
  name: string;
  category: "technical" | "soft" | "tool" | "language";
  proficiency?: string | null;
  years_experience?: number | null;
  created_at: string;
}

export interface WorkExperience {
  id: string;
  company_name: string;
  job_title: string;
  location?: string | null;
  employment_type?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  is_current: boolean;
  description?: string | null;
  achievements: string[];
  technologies: string[];
  created_at: string;
}

export interface Education {
  id: string;
  institution: string;
  degree: string;
  field_of_study?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  grade?: string | null;
  description?: string | null;
  created_at: string;
}

export interface Certification {
  id: string;
  name: string;
  issuing_organization?: string | null;
  issue_date?: string | null;
  expiry_date?: string | null;
  credential_id?: string | null;
  credential_url?: string | null;
  created_at: string;
}

export interface FullCareerProfile {
  profile: UserProfile;
  skills: UserSkill[];
  work_experiences: WorkExperience[];
  education: Education[];
  certifications: Certification[];
}

export interface UserPreference {
  id: string;
  user_id: string;
  min_match_threshold: number;
  auto_analyze_jobs: boolean;
  auto_match_jobs: boolean;
  email_notifications: boolean;
  reminder_days_before_followup: number;
  preferred_sources: string[];
  target_keywords: string[];
  greenhouse_boards: string[];
  lever_sites: string[];
  rss_feeds: string[];
  updated_at: string;
}

export interface Resume {
  id: string;
  user_id: string;
  title: string;
  original_filename: string;
  file_type: string;
  file_size_bytes: number;
  raw_text: string;
  parsed_data: Record<string, unknown>;
  is_primary: boolean;
  parse_status: string;
  parse_error?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ResumeVersion {
  id: string;
  user_id: string;
  resume_id: string;
  job_id?: string | null;
  version_number: number;
  title: string;
  content_json: Record<string, unknown>;
  rendered_markdown: string;
  ats_keywords_matched: string[];
  customization_notes?: string | null;
  pdf_export_path?: string | null;
  docx_export_path?: string | null;
  is_customized: boolean;
  created_at: string;
  updated_at: string;
}

export interface JobSkill {
  name: string;
  requirement_type: string;
}

export interface Job {
  id: string;
  external_id: string;
  source: string;
  title: string;
  company_name: string;
  description: string;
  requirements_summary?: string | null;
  experience_level?: string | null;
  min_years_experience?: number | null;
  location?: string | null;
  country?: string | null;
  remote_eligible: boolean;
  remote_type: string;
  salary_min?: number | null;
  salary_max?: number | null;
  salary_currency?: string | null;
  salary_text?: string | null;
  employment_type?: string | null;
  application_url: string;
  international_applicants_explicit: boolean;
  visa_sponsorship_stated?: boolean | null;
  posted_at?: string | null;
  discovered_at: string;
  analysis_status: string;
  analyzed_data: Record<string, unknown>;
  skills: JobSkill[];
}

export interface JobListResponse {
  items: Job[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface JobMatch {
  id: string;
  user_id: string;
  job_id: string;
  resume_id?: string | null;
  overall_score: number;
  technical_skill_score: number;
  experience_score: number;
  education_score: number;
  location_score: number;
  remote_score: number;
  semantic_score: number;
  matching_skills: string[];
  missing_skills: string[];
  reasons: string[];
  improvement_suggestions: string[];
  analysis_notes?: string | null;
  computed_at: string;
  job?: Job | null;
}

export interface SavedJob {
  id: string;
  user_id: string;
  job_id: string;
  status: string;
  notes?: string | null;
  created_at: string;
  job?: Job | null;
}

export interface CoverLetter {
  id: string;
  user_id: string;
  job_id?: string | null;
  resume_id?: string | null;
  title: string;
  company_name: string;
  job_title: string;
  content: string;
  tone: string;
  created_at: string;
  updated_at: string;
}

export interface ApplicationEvent {
  id: string;
  event_type: string;
  from_status?: string | null;
  to_status?: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export type ApplicationStatus =
  | "saved"
  | "shortlisted"
  | "prepared"
  | "awaiting_approval"
  | "approved"
  | "submitted"
  | "interview"
  | "offer"
  | "rejected"
  | "withdrawn"
  | "manual_required";

export interface Application {
  id: string;
  user_id: string;
  job_id: string;
  resume_version_id?: string | null;
  cover_letter_id?: string | null;
  status: ApplicationStatus;
  application_url: string;
  automation_permitted: boolean;
  form_fields_snapshot: Record<string, unknown>;
  prepared_answers: Record<string, unknown>;
  user_approved: boolean;
  approved_at?: string | null;
  submitted_at?: string | null;
  confirmation_reference?: string | null;
  follow_up_date?: string | null;
  notes?: string | null;
  created_at: string;
  updated_at: string;
  events: ApplicationEvent[];
}

export interface DashboardSummary {
  total_jobs_discovered: number;
  high_match_jobs: number;
  saved_jobs: number;
  applications_submitted: number;
  interviews: number;
  offers: number;
  rejections: number;
  response_rate_percent: number;
  recent_matches: Array<{
    job_id: string;
    title: string;
    company_name: string;
    location?: string | null;
    remote_eligible: boolean;
    overall_score: number;
    matching_skills: string[];
    missing_skills: string[];
  }>;
  recommended_actions: string[];
}

export interface AssistantChatResponse {
  answer: string;
  suggested_actions: string[];
  referenced_job_ids: string[];
}
