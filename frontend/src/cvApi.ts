const API_URL = "/api";

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = sessionStorage.getItem("access_token");
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers ?? {}),
    },
  });

  if (!response.ok) {
    let detail = "İstek başarısız oldu.";
    try {
      const data = (await response.json()) as { detail?: string };
      if (data.detail) detail = data.detail;
    } catch {
      /* gövde JSON değilse genel mesaj kullanılır */
    }
    throw new Error(detail);
  }

  return (await response.json()) as T;
}

export interface ResumeListItem {
  id: string;
  original_filename?: string;
  file_name?: string;
  created_at?: string;
}

export interface ProfileImportResult {
  applied: Record<string, string[]>;
  skipped_fields: string[];
  profile_completeness: number;
}

export function listResumes(): Promise<ResumeListItem[]> {
  return request<ResumeListItem[]>("/resumes");
}

export function importProfileFromResume(payload: {
  resume_id?: string;
  text?: string;
  overwrite?: boolean;
}): Promise<ProfileImportResult> {
  return request<ProfileImportResult>("/profile/import-from-resume", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
