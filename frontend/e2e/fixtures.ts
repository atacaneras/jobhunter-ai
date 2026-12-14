import { test as base, expect, type Page } from "@playwright/test";

const API = process.env.E2E_API_URL ?? "http://localhost:8000/api";

export interface TestAccount {
  email: string;
  password: string;
  accessToken: string;
  refreshToken: string;
}

export async function registerViaApi(): Promise<TestAccount> {
  const email = `e2e-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;
  const password = "e2e-password-123";
  const res = await fetch(`${API}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    throw new Error(`register failed: ${res.status} ${await res.text()}`);
  }
  // Register returns only the user profile; log in to obtain tokens.
  return loginViaApi(email, password);
}

export async function loginViaApi(
  email: string,
  password: string,
): Promise<TestAccount> {
  const res = await fetch(`${API}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    throw new Error(`login failed: ${res.status} ${await res.text()}`);
  }
  const data = (await res.json()) as {
    access_token: string;
    refresh_token: string;
  };
  return { email, password, accessToken: data.access_token, refreshToken: data.refresh_token };
}

export async function seedSession(page: Page, account: TestAccount): Promise<void> {
  await page.goto("/");
  await page.evaluate(
    ([access, refresh]) => {
      sessionStorage.setItem("access_token", access);
      sessionStorage.setItem("refresh_token", refresh);
    },
    [account.accessToken, account.refreshToken],
  );
  await page.reload();
  await expect(page.getByRole("button", { name: "Profil" }).first()).toBeVisible();
}

export async function apiGet<T>(
  account: TestAccount,
  path: string,
): Promise<T> {
  const res = await fetch(`${API}${path}`, {
    headers: { Authorization: `Bearer ${account.accessToken}` },
  });
  if (!res.ok) {
    throw new Error(`GET ${path} failed: ${res.status} ${await res.text()}`);
  }
  return (await res.json()) as T;
}

export async function apiPost<T>(
  account: TestAccount,
  path: string,
  body: unknown,
): Promise<T> {
  const res = await fetch(`${API}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${account.accessToken}`,
    },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    throw new Error(`POST ${path} failed: ${res.status} ${await res.text()}`);
  }
  return (await res.json()) as T;
}

interface Fixtures {
  account: TestAccount;
}

export const test = base.extend<Fixtures>({
  account: async ({}, use) => {
    const account = await registerViaApi();
    await use(account);
  },
});

export { expect };
