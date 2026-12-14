const API_URL = "/api";

export interface SecurityUser {
  id: string;
  email: string;
  is_active: boolean;
  is_admin: boolean;
  email_verified: boolean;
}

export interface SecurityMessage {
  message: string;
  dev_token?: string | null;
}

interface AuthTokens {
  access_token: string;
  refresh_token: string;
}

export function clearSession() {
  sessionStorage.removeItem("access_token");
  sessionStorage.removeItem("refresh_token");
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
    sessionStorage.setItem("access_token", tokens.access_token);
    sessionStorage.setItem("refresh_token", tokens.refresh_token);

    return tokens.access_token;
  } catch {
    return null;
  }
}

async function request<T>(
  endpoint: string,
  options: RequestInit = {},
  authenticated = false
): Promise<T> {
  const headers = new Headers(options.headers);

  if (options.body) {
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
    const refreshedToken = await refreshAccessToken();

    if (refreshedToken) {
      headers.set("Authorization", `Bearer ${refreshedToken}`);
      response = await fetch(`${API_URL}${endpoint}`, {
        ...options,
        headers,
      });
    } else {
      clearSession();
    }
  }

  return parseResponse<T>(response);
}

export async function getSecurityMe() {
  return request<SecurityUser>("/auth/me", {}, true);
}

export async function forgotPassword(email: string) {
  return request<SecurityMessage>("/auth/forgot-password", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export async function resetPassword(token: string, newPassword: string) {
  return request<SecurityMessage>("/auth/reset-password", {
    method: "POST",
    body: JSON.stringify({ token, new_password: newPassword }),
  });
}

export async function verifyEmail(token: string) {
  return request<SecurityMessage>("/auth/verify-email", {
    method: "POST",
    body: JSON.stringify({ token }),
  });
}

export async function resendVerification() {
  return request<SecurityMessage>(
    "/auth/resend-verification",
    { method: "POST" },
    true
  );
}

export async function logoutAll() {
  return request<SecurityMessage>(
    "/auth/logout-all",
    { method: "POST" },
    true
  );
}
