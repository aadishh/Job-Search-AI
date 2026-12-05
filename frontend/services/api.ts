import type {
  Application,
  AssistantChatResponse,
  AuthResponse,
  Certification,
  CoverLetter,
  DashboardSummary,
  Education,
  FullCareerProfile,
  Job,
  JobListResponse,
  JobMatch,
  Resume,
  ResumeVersion,
  SavedJob,
  TokenResponse,
  User,
  UserPreference,
  UserProfile,
  UserSkill,
  WorkExperience,
} from "@/types/api";

const rawApiBase = (
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1"
).replace(/\/+$/, "");

const API_BASE = rawApiBase.endsWith("/api/v1")
  ? rawApiBase
  : `${rawApiBase}/api/v1`;

const ACCESS_KEY = "jobagent_access_token";
const REFRESH_KEY = "jobagent_refresh_token";

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(ACCESS_KEY);
}

export function setTokens(tokens: TokenResponse): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(ACCESS_KEY, tokens.access_token);
  window.localStorage.setItem(REFRESH_KEY, tokens.refresh_token);
}

export function clearTokens(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(ACCESS_KEY);
  window.localStorage.removeItem(REFRESH_KEY);
}

async function refreshAccessToken(): Promise<string | null> {
  if (typeof window === "undefined") return null;
  const refresh = window.localStorage.getItem(REFRESH_KEY);
  if (!refresh) return null;
  try {
    const res = await fetch(`${API_BASE}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refresh }),
    });
    if (!res.ok) {
      clearTokens();
      return null;
    }
    const tokens: TokenResponse = await res.json();
    setTokens(tokens);
    return tokens.access_token;
  } catch {
    return null;
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  retryOn401 = true
): Promise<T> {
  const token = getAccessToken();
  const headers = new Headers(options.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401 && retryOn401) {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      return apiRequest<T>(path, options, false);
    }
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody?.detail) {
        message =
          typeof errBody.detail === "string"
            ? errBody.detail
            : JSON.stringify(errBody.detail);
      }
    } catch {
      // ignore JSON parse failure
    }
    throw new Error(message);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  // Auth
  register: (payload: { email: string; password: string; full_name: string }) =>
    apiRequest<AuthResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  login: (payload: { email: string; password: string }) =>
    apiRequest<AuthResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  me: () => apiRequest<User>("/auth/me"),
  updateMe: (payload: {
    full_name?: string;
    current_password?: string;
    new_password?: string;
  }) =>
    apiRequest<User>("/auth/me", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  // Dashboard
  getDashboardSummary: () => apiRequest<DashboardSummary>("/dashboard/summary"),

  // Profile
  getFullProfile: () => apiRequest<FullCareerProfile>("/profile"),
  updateProfile: (payload: Partial<UserProfile>) =>
    apiRequest<UserProfile>("/profile", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  addSkill: (payload: {
    name: string;
    category: "technical" | "soft" | "tool" | "language";
    proficiency?: string;
  }) =>
    apiRequest<UserSkill>("/profile/skills", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteSkill: (id: string) =>
    apiRequest<void>(`/profile/skills/${id}`, { method: "DELETE" }),
  addExperience: (payload: Omit<WorkExperience, "id" | "created_at">) =>
    apiRequest<WorkExperience>("/profile/experiences", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteExperience: (id: string) =>
    apiRequest<void>(`/profile/experiences/${id}`, { method: "DELETE" }),
  addEducation: (payload: Omit<Education, "id" | "created_at">) =>
    apiRequest<Education>("/profile/education", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteEducation: (id: string) =>
    apiRequest<void>(`/profile/education/${id}`, { method: "DELETE" }),
  addCertification: (payload: Omit<Certification, "id" | "created_at">) =>
    apiRequest<Certification>("/profile/certifications", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteCertification: (id: string) =>
    apiRequest<void>(`/profile/certifications/${id}`, { method: "DELETE" }),
  getPreferences: () => apiRequest<UserPreference>("/profile/preferences"),
  updatePreferences: (payload: Partial<UserPreference>) =>
    apiRequest<UserPreference>("/profile/preferences", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  // Resumes
  uploadResume: (formData: FormData) =>
    apiRequest<Resume>("/resumes/upload", {
      method: "POST",
      body: formData,
    }),
  listResumes: () => apiRequest<Resume[]>("/resumes"),
  updateResume: (
    id: string,
    payload: {
      title?: string;
      is_primary?: boolean;
      parsed_data?: Record<string, unknown>;
    }
  ) =>
    apiRequest<Resume>(`/resumes/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  reparseResume: (id: string) =>
    apiRequest<Resume>(`/resumes/${id}/parse`, { method: "POST" }),
  syncResumeToProfile: (id: string) =>
    apiRequest<{ status: string; added_skills: number }>(
      `/resumes/${id}/sync-profile`,
      { method: "POST" }
    ),
  deleteResume: (id: string) =>
    apiRequest<void>(`/resumes/${id}`, { method: "DELETE" }),
  customizeResume: (resumeId: string, payload: { job_id: string; title?: string }) =>
    apiRequest<ResumeVersion>(`/resumes/${resumeId}/customize`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listResumeVersions: (resumeId: string) =>
    apiRequest<ResumeVersion[]>(`/resumes/${resumeId}/versions`),
  compareResumeVersion: (versionId: string) =>
    apiRequest<{
      original_resume_id: string;
      original_parsed_data: Record<string, unknown>;
      version: ResumeVersion;
      added_keywords: string[];
    }>(`/resumes/versions/${versionId}/compare`),
  exportResumeUrl: (versionId: string, fmt: "pdf" | "docx") =>
    `${API_BASE}/resumes/versions/${versionId}/export/${fmt}`,

  // Jobs & Matching
  discoverJobs: (payload: {
    query?: string;
    location?: string;
    country?: string;
    remote_only?: boolean;
    sources?: string[];
    greenhouse_boards?: string[];
    lever_sites?: string[];
    rss_feeds?: string[];
    limit_per_source?: number;
  }) =>
    apiRequest<{
      fetched_count: number;
      created_count: number;
      duplicate_count: number;
      sources_queried: string[];
      errors: Record<string, string>;
    }>("/jobs/discover", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  searchJobs: (params: Record<string, string | number | boolean | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "" && v !== false) {
        qs.set(k, String(v));
      }
    });
    return apiRequest<JobListResponse>(`/jobs?${qs.toString()}`);
  },
  getJob: (id: string) => apiRequest<Job>(`/jobs/${id}`),
  analyzeJob: (id: string) =>
    apiRequest<Record<string, unknown>>(`/jobs/${id}/analyze`, { method: "POST" }),
  matchJob: (id: string) =>
    apiRequest<JobMatch>(`/jobs/${id}/match`, { method: "POST" }),
  matchBatch: (limit = 15) =>
    apiRequest<JobMatch[]>(`/jobs/match-batch?limit=${limit}`, { method: "POST" }),
  listMatches: (minScore?: number) =>
    apiRequest<JobMatch[]>(
      `/jobs/matches${minScore !== undefined ? `?min_score=${minScore}` : ""}`
    ),
  saveJob: (id: string, status: "saved" | "shortlisted" | "archived" = "saved", notes?: string) =>
    apiRequest<SavedJob>(`/jobs/${id}/save`, {
      method: "POST",
      body: JSON.stringify({ status, notes }),
    }),
  listSavedJobs: () => apiRequest<SavedJob[]>("/jobs/saved"),

  // Cover Letters
  generateCoverLetter: (payload: {
    job_id: string;
    resume_id?: string;
    tone?: string;
  }) =>
    apiRequest<CoverLetter>("/cover-letters/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listCoverLetters: () => apiRequest<CoverLetter[]>("/cover-letters"),
  updateCoverLetter: (id: string, payload: { title?: string; content?: string }) =>
    apiRequest<CoverLetter>(`/cover-letters/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  regenerateCoverLetter: (id: string, tone = "professional") =>
    apiRequest<CoverLetter>(`/cover-letters/${id}/regenerate?tone=${tone}`, {
      method: "POST",
    }),
  deleteCoverLetter: (id: string) =>
    apiRequest<void>(`/cover-letters/${id}`, { method: "DELETE" }),
  exportCoverLetterUrl: (id: string, fmt: "pdf" | "docx") =>
    `${API_BASE}/cover-letters/${id}/export/${fmt}`,

  // Applications
  createApplication: (payload: {
    job_id: string;
    resume_version_id?: string;
    cover_letter_id?: string;
    status?: string;
    notes?: string;
  }) =>
    apiRequest<Application>("/applications", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listApplications: () => apiRequest<Application[]>("/applications"),
  updateApplication: (
    id: string,
    payload: { status?: string; notes?: string; follow_up_date?: string }
  ) =>
    apiRequest<Application>(`/applications/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  prepareApplication: (
    id: string,
    payload: {
      resume_version_id?: string;
      cover_letter_id?: string;
      custom_answers?: Record<string, string>;
    }
  ) =>
    apiRequest<Application>(`/applications/${id}/prepare`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  approveApplication: (
    id: string,
    payload: {
      approved: boolean;
      confirm_submission: boolean;
      edited_answers?: Record<string, string>;
    }
  ) =>
    apiRequest<Application>(`/applications/${id}/approve`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteApplication: (id: string) =>
    apiRequest<void>(`/applications/${id}`, { method: "DELETE" }),

  // Assistant
  chatAssistant: (payload: { message: string; job_id?: string }) =>
    apiRequest<AssistantChatResponse>("/assistant/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};

export async function downloadWithAuth(url: string, filename: string): Promise<void> {
  const token = getAccessToken();
  const res = await fetch(url, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!res.ok) {
    throw new Error(`Export failed (${res.status})`);
  }
  const blob = await res.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objUrl);
}
