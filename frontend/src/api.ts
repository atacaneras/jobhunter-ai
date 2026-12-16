const API_URL = "/api";

export interface User {
  id: string;
  email: string;
  is_active: boolean;
  is_admin: boolean;
}

interface AuthTokens {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface UserProfile {
  id: string;
  user_id: string;
  full_name: string | null;
  headline: string | null;
  summary: string | null;
  experience_level: string | null;
  skills: string[];
  target_job_titles: string[];
  preferred_locations: string[];
  work_modes: string[];
  languages: string[];
  employment_types: string[];
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string;
  open_to_relocation: boolean;
}

export type ProfileUpdate = Partial<Omit<UserProfile, "id" | "user_id">>;

export interface Resume {
  id: string;
  original_filename: string;
  content_type: string;
  file_size: number;
  created_at: string;
}

export interface CVAnalysis {
  full_name: string | null;
  headline: string | null;
  professional_summary: string | null;
  experience_level: string | null;
  total_experience_years: number | null;
  skills: string[];
  suggested_job_titles: string[];
  languages: {
    language: string;
    proficiency: string | null;
  }[];
  work_experience: {
    job_title: string | null;
    company: string | null;
    location: string | null;
    start_date: string | null;
    end_date: string | null;
    description: string[];
  }[];
  education: {
    institution: string | null;
    degree: string | null;
    field_of_study: string | null;
    start_date: string | null;
    end_date: string | null;
  }[];
  certifications: string[];
  missing_or_unclear_information: string[];
}

function saveTokens(tokens: AuthTokens) {
  sessionStorage.setItem("access_token", tokens.access_token);
  sessionStorage.setItem("refresh_token", tokens.refresh_token);
}

export function clearTokens() {
  sessionStorage.removeItem("access_token");
  sessionStorage.removeItem("refresh_token");
}

let refreshPromise: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const refreshToken = sessionStorage.getItem("refresh_token");

  if (!refreshToken) return null;

  try {
    const response = await fetch(`${API_URL}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });

    if (!response.ok) return null;

    const tokens = (await response.json()) as AuthTokens;
    saveTokens(tokens);

    return tokens.access_token;
  } catch {
    return null;
  }
}

function getRefreshedToken(): Promise<string | null> {
  if (!refreshPromise) {
    refreshPromise = refreshAccessToken().finally(() => {
      refreshPromise = null;
    });
  }

  return refreshPromise;
}

async function parseResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let message = `Request failed (${response.status})`;

    try {
      const data = await response.json();
      message = data.detail || message;
    } catch {
      // Non-JSON error response
    }

    throw new Error(
      typeof message === "string" ? message : JSON.stringify(message)
    );
  }

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

async function request<T>(
  endpoint: string,
  options: RequestInit = {},
  authenticated = false
): Promise<T> {
  const headers = new Headers(options.headers);

  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  if (authenticated) {
    const token = sessionStorage.getItem("access_token");
    if (token) headers.set("Authorization", `Bearer ${token}`);
  }

  let response = await fetch(`${API_URL}${endpoint}`, {
    ...options,
    headers,
  });

  if (authenticated && response.status === 401) {
    const refreshedToken = await getRefreshedToken();

    if (refreshedToken) {
      headers.set("Authorization", `Bearer ${refreshedToken}`);
      response = await fetch(`${API_URL}${endpoint}`, {
        ...options,
        headers,
      });
    } else {
      clearTokens();
      window.dispatchEvent(new Event("auth:expired"));
    }
  }

  return parseResponse<T>(response);
}

export async function register(email: string, password: string) {
  return request<User>("/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export async function login(email: string, password: string) {
  const tokens = await request<AuthTokens>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });

  saveTokens(tokens);
  return tokens;
}

export async function googleLogin(credential: string) {
  const tokens = await request<AuthTokens>("/auth/google", {
    method: "POST",
    body: JSON.stringify({ credential }),
  });

  saveTokens(tokens);
  return tokens;
}

export async function getMe() {
  return request<User>("/auth/me", {}, true);
}

export async function getProfile() {
  return request<UserProfile>("/profile", {}, true);
}

export async function updateProfile(data: ProfileUpdate) {
  return request<UserProfile>(
    "/profile",
    {
      method: "PUT",
      body: JSON.stringify(data),
    },
    true
  );
}

export async function getResumes() {
  return request<Resume[]>("/resumes", {}, true);
}

export async function uploadResume(file: File) {
  const formData = new FormData();
  formData.append("file", file);

  return request<Resume>(
    "/resumes/upload",
    {
      method: "POST",
      body: formData,
    },
    true
  );
}

export async function analyzeResume(resumeId: string) {
  return request<CVAnalysis>(
    `/resumes/${resumeId}/analyze`,
    {
      method: "POST",
    },
    true
  );
}

export async function deleteResume(resumeId: string) {
  return request<{ deleted: boolean }>(
    `/resumes/${resumeId}`,
    { method: "DELETE" },
    true
  );
}

export async function logout() {
  clearTokens();
}


export interface WorkExperience {
  id: string;
  job_title: string;
  company: string;
  location: string | null;
  start_date: string | null;
  end_date: string | null;
  description: string[];
  sort_order: number;
}

export interface Education {
  id: string;
  institution: string;
  degree: string | null;
  field_of_study: string | null;
  start_date: string | null;
  end_date: string | null;
  sort_order: number;
}

export interface Certification {
  id: string;
  name: string;
  issuer: string | null;
  issue_date: string | null;
  expiry_date: string | null;
  credential_id: string | null;
  credential_url: string | null;
  sort_order: number;
}

export type WorkExperienceCreate = Omit<WorkExperience, "id">;
export type EducationCreate = Omit<Education, "id">;
export type CertificationCreate = Omit<Certification, "id">;

export async function getWorkExperiences() {
  return request<WorkExperience[]>("/career/work-experiences", {}, true);
}

export async function createWorkExperience(data: WorkExperienceCreate) {
  return request<WorkExperience>(
    "/career/work-experiences",
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    true
  );
}

export async function updateWorkExperience(
  id: string,
  data: Partial<WorkExperienceCreate>
) {
  return request<WorkExperience>(
    `/career/work-experiences/${id}`,
    {
      method: "PUT",
      body: JSON.stringify(data),
    },
    true
  );
}

export async function deleteWorkExperience(id: string) {
  return request<void>(
    `/career/work-experiences/${id}`,
    { method: "DELETE" },
    true
  );
}

export async function getEducation() {
  return request<Education[]>("/career/education", {}, true);
}

export async function createEducation(data: EducationCreate) {
  return request<Education>(
    "/career/education",
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    true
  );
}

export async function updateEducation(
  id: string,
  data: Partial<EducationCreate>
) {
  return request<Education>(
    `/career/education/${id}`,
    {
      method: "PUT",
      body: JSON.stringify(data),
    },
    true
  );
}

export async function deleteEducation(id: string) {
  return request<void>(
    `/career/education/${id}`,
    { method: "DELETE" },
    true
  );
}

export async function getCertifications() {
  return request<Certification[]>("/career/certifications", {}, true);
}

export async function createCertification(data: CertificationCreate) {
  return request<Certification>(
    "/career/certifications",
    {
      method: "POST",
      body: JSON.stringify(data),
    },
    true
  );
}

export async function updateCertification(
  id: string,
  data: Partial<CertificationCreate>
) {
  return request<Certification>(
    `/career/certifications/${id}`,
    {
      method: "PUT",
      body: JSON.stringify(data),
    },
    true
  );
}

export async function deleteCertification(id: string) {
  return request<void>(
    `/career/certifications/${id}`,
    { method: "DELETE" },
    true
  );
}


export interface Job {
  id: string;
  source: string;
  source_job_id: string | null;
  title: string;
  company: string;
  location: string | null;
  country: string | null;
  description: string | null;
  employment_type: string | null;
  work_mode: string | null;
  experience_level: string | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  application_url: string;
  skills: string[];
  published_at: string | null;
  expires_at: string | null;
  is_active: boolean;
  created_at: string;
}

export interface JobSearchResponse {
  items: Job[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface JobMatch extends Job {
  match_score: number;
  matched_skills: string[];
  missing_skills: string[];
  suggestions: string[];
  match_reasons: string[];
  why_low: string[];
}

export interface JobMatchSearchResponse {
  items: JobMatch[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface JobSearchParams {
  search?: string;
  location?: string;
  work_mode?: string;
  employment_type?: string;
  source?: string;
  page?: number;
  page_size?: number;
}

export async function getJobs(params: JobSearchParams = {}) {
  const query = new URLSearchParams();

  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      query.set(key, String(value));
    }
  });

  const queryString = query.toString();

  return request<JobSearchResponse>(
    `/jobs${queryString ? `?${queryString}` : ""}`,
    {},
    true
  );
}

export async function getJob(id: string) {
  return request<Job>(`/jobs/${id}`, {}, true);
}

export async function getSimilarJobs(jobId: string, limit = 4) {
  return request<Job[]>(
    `/jobs/${jobId}/similar?limit=${limit}`,
    {},
    true
  );
}

export async function getJobMatches(
  page = 1,
  pageSize = 10,
  options?: { minScore?: number; hideTracked?: boolean; sort?: "score" | "newest" }
) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
    min_score: String(options?.minScore ?? 0),
    hide_tracked: String(options?.hideTracked ?? false),
  });
  return request<JobMatchSearchResponse>(
    `/jobs/matches?${params.toString()}`,
    {},
    true
  );
}

export type ApplicationStatus =
  | "saved"
  | "applied"
  | "interview"
  | "offer"
  | "rejected"
  | "withdrawn";

export interface ApplicationEvent {
  id: number;
  status: ApplicationStatus;
  note: string | null;
  created_at: string;
}

export interface Application {
  id: string;
  job_id: string | null;
  job_title: string;
  company: string;
  application_url: string;
  source: string;
  status: ApplicationStatus;
  notes: string | null;
  applied_at: string | null;
  follow_up_at: string | null;
  interview_at: string | null;
  created_at: string;
  updated_at: string;
  events: ApplicationEvent[];
}

export async function getApplications() {
  return request<Application[]>("/applications", {}, true);
}

export async function saveApplication(
  jobId: string,
  status: ApplicationStatus = "saved"
) {
  return request<Application>(
    "/applications",
    {
      method: "POST",
      body: JSON.stringify({ job_id: jobId, status }),
    },
    true
  );
}

export async function updateApplication(
  applicationId: string,
  data: {
    status?: ApplicationStatus;
    notes?: string | null;
    follow_up_at?: string | null;
    interview_at?: string | null;
  }
) {
  return request<Application>(
    `/applications/${applicationId}`,
    {
      method: "PATCH",
      body: JSON.stringify(data),
    },
    true
  );
}

export async function deleteApplication(applicationId: string) {
  return request<void>(
    `/applications/${applicationId}`,
    { method: "DELETE" },
    true
  );
}
export interface SourceSyncEvent {
  id: number;
  source: string;
  status: string;
  jobs_count: number;
  error: string | null;
  started_at: string;
  finished_at: string | null;
  duration_ms: number | null;
}

export interface SourceStatus {
  source: string;
  last_attempt_at: string | null;
  last_successful_full_sync_at: string | null;
  supports_full_sync: boolean;
  last_status: string | null;
  last_error: string | null;
  last_jobs_count: number;
  active_jobs: number;
  total_jobs: number;
  consecutive_failures: number;
  success_rate_24h: number | null;
  runs_24h: number;
  events: SourceSyncEvent[];
}

export interface SourceListResponse {
  items: SourceStatus[];
}

export interface CollectionTaskStatus {
  task_id: string;
  status: string;
  result?: Record<string, unknown>;
  error?: string;
}

export interface DailyJobCount {
  date: string;
  count: number;
}

export async function getAdminDailyJobs(days = 7) {
  return request<DailyJobCount[]>(`/admin/jobs/daily?days=${days}`, {}, true);
}

export async function purgePassiveJobs(days = 30) {
  return request<{ deleted: number; days: number }>(
    `/admin/jobs/purge-passive?days=${days}`,
    { method: "POST" },
    true
  );
}

export type JobReportReason =
  | "broken_link"
  | "duplicate"
  | "irrelevant"
  | "spam"
  | "other";

export interface JobReportResponse {
  id: string;
  job_id: string;
  reason: string;
  detail: string | null;
  status: string;
  created_at: string;
}

export async function reportJob(
  jobId: string,
  reason: JobReportReason,
  detail?: string
) {
  return request<JobReportResponse>(
    `/jobs/${jobId}/report`,
    { method: "POST", body: JSON.stringify({ reason, detail: detail || null }) },
    true
  );
}

export async function hideJob(jobId: string) {
  return request<{ hidden: boolean }>(`/jobs/${jobId}/hide`, { method: "POST" }, true);
}

export interface AdminJobReport {
  id: string;
  job_id: string;
  job_title: string;
  company: string;
  reporter_email: string;
  reason: string;
  detail: string | null;
  status: string;
  created_at: string;
}

export async function getAdminReports(status = "open") {
  return request<AdminJobReport[]>(`/admin/reports?status=${status}`, {}, true);
}

export async function resolveReport(id: string, action: "dismiss" | "deactivate") {
  return request<AdminJobReport>(
    `/admin/reports/${id}/resolve`,
    { method: "POST", body: JSON.stringify({ action }) },
    true
  );
}

export async function deactivateJob(jobId: string) {
  return request<{ job_id: string; is_active: boolean }>(
    `/admin/jobs/${jobId}/deactivate`,
    { method: "POST" },
    true
  );
}

export interface SavedSearch {
  id: string;
  name: string;
  criteria: Record<string, unknown>;
  notify_in_app: boolean;
  notify_email: boolean;
  frequency: "instant" | "daily";
  created_at: string;
  new_count: number;
}

export async function getSavedSearches() {
  return request<SavedSearch[]>("/saved-searches", {}, true);
}

export async function createSavedSearch(name: string, criteria: Record<string, unknown>) {
  return request<SavedSearch>(
    "/saved-searches",
    { method: "POST", body: JSON.stringify({ name, criteria }) },
    true
  );
}

export async function deleteSavedSearch(id: string) {
  return request<{ deleted: boolean }>(`/saved-searches/${id}`, { method: "DELETE" }, true);
}

export async function updateSavedSearch(
  id: string,
  data: { notify_in_app?: boolean; notify_email?: boolean; frequency?: "instant" | "daily" }
) {
  return request<SavedSearch>(`/saved-searches/${id}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  }, true);
}

export interface JobNotification {
  id: string;
  kind: string;
  title: string;
  body: string;
  payload: Record<string, unknown>;
  is_read: boolean;
  created_at: string;
}

export async function getNotifications(unreadOnly = false) {
  return request<JobNotification[]>(
    `/notifications?unread_only=${unreadOnly}&limit=50`,
    {},
    true
  );
}

export async function getUnreadNotificationCount() {
  return request<{ count: number }>("/notifications/unread-count", {}, true);
}

export async function markAllNotificationsRead() {
  return request<{ updated: number }>("/notifications/read-all", { method: "POST" }, true);
}

export async function markNotificationRead(id: string) {
  return request<JobNotification>(`/notifications/${id}/read`, { method: "POST" }, true);
}

export async function deleteNotification(id: string) {
  return request<{ deleted: boolean }>(`/notifications/${id}`, { method: "DELETE" }, true);
}

export async function generateCoverLetter(
  jobId: string,
  language: "en" | "tr" = "en"
) {
  return request<{ cover_letter: string }>(
    `/jobs/${jobId}/cover-letter?language=${language}`,
    { method: "POST" },
    true
  );
}

export async function getAdminSources() {
  return request<SourceListResponse>("/admin/sources", {}, true);
}

export async function getSourceEvents(source: string, limit = 50) {
  return request<SourceSyncEvent[]>(
    `/admin/sources/${encodeURIComponent(source)}/events?limit=${limit}`,
    {},
    true
  );
}

export async function triggerJobCollection(fullSync = false) {
  return request<{
    message: string;
    task_id: string;
    full_sync: boolean;
    status: string;
  }>(
    `/jobs/collect?full_sync=${fullSync ? "true" : "false"}`,
    { method: "POST" },
    true
  );
}

export async function triggerSourceSync(source: string, fullSync = false) {
  return request<{
    message: string;
    task_id: string;
    source: string;
    full_sync: boolean;
    status: string;
  }>(
    `/admin/sources/${encodeURIComponent(source)}/sync?full_sync=${fullSync ? "true" : "false"}`,
    { method: "POST" },
    true
  );
}

export async function getCollectionTaskStatus(taskId: string) {
  return request<CollectionTaskStatus>(
    `/jobs/collect/${taskId}`,
    {},
    true
  );
}


export async function runBrokenLinkCheck() {
  return request<{ message: string; task_id: string; status: string }>("/admin/jobs/broken-link-check", { method: "POST" }, true);
}


export async function markJobSeen(jobId: string) {
  return request<{ ok: boolean }>(`/jobs/${jobId}/seen`, { method: "POST" }, true);
}

export async function getSeenJobIds() {
  return request<{ ids: string[] }>("/jobs/seen/ids", {}, true);
}
