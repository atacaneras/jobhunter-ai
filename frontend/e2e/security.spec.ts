import { expect, seedSession, test } from "./fixtures";

const API = process.env.E2E_API_URL ?? "http://localhost:8000/api";

async function loginUi(page: import("@playwright/test").Page, email: string, password: string) {
  await page.getByPlaceholder("ornek@email.com").fill(email);
  await page.getByPlaceholder("En az 8 karakter").fill(password);
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: "Profil" }).first()).toBeVisible({
    timeout: 15_000,
  });
}

test("password reset flow: request code, set new password, login with it", async ({
  page,
  account,
}) => {
  await page.goto("/");
  await page.evaluate(() => sessionStorage.clear());
  await page.reload();

  const newPassword = "new-password-456";

  await page.getByRole("button", { name: /şifremi unuttum/i }).click();
  await page.getByPlaceholder("ornek@email.com").fill(account.email);
  await page.getByRole("button", { name: /kodu gönder/i }).click();

  // Dev mode auto-fills the reset code.
  const tokenInput = page.locator("#reset-token");
  await expect(tokenInput).toBeVisible({ timeout: 15_000 });
  await expect(tokenInput).not.toHaveValue("");

  await page.locator("#new-password").fill(newPassword);
  await page.getByRole("button", { name: /şifremi güncelle/i }).click();

  await expect(page.getByRole("button", { name: /girişe dön/i })).toBeVisible({
    timeout: 15_000,
  });
  await page.getByRole("button", { name: /girişe dön/i }).click();

  // Old password no longer works.
  await loginUiExpectFailure(page, account.email, account.password);

  // New password works.
  await loginUi(page, account.email, newPassword);
});

async function loginUiExpectFailure(
  page: import("@playwright/test").Page,
  email: string,
  password: string,
) {
  await page.getByPlaceholder("ornek@email.com").fill(email);
  await page.getByPlaceholder("En az 8 karakter").fill(password);
  await page.keyboard.press("Enter");
  await expect(page.locator(".message.error").first()).toBeVisible({
    timeout: 10_000,
  });
  await expect(page.getByPlaceholder("ornek@email.com")).toBeVisible();
}

test("email verification via security card", async ({ page, account }) => {
  await seedSession(page, account);
  await page.getByRole("button", { name: "Profil" }).first().click();

  await expect(page.getByText("Doğrulanmadı")).toBeVisible({ timeout: 15_000 });

  await page.getByRole("button", { name: "Doğrulama gönder" }).click();

  const tokenInput = page.locator("#verify-token");
  await expect(tokenInput).not.toHaveValue("", { timeout: 15_000 });

  await page.getByRole("button", { name: "Doğrula", exact: true }).click();

  await expect(page.getByText("Doğrulanmış")).toBeVisible({ timeout: 15_000 });
});

test("logout from all devices invalidates the old token", async ({ page, account }) => {
  page.on("dialog", (dialog) => void dialog.accept());

  await seedSession(page, account);
  await page.getByRole("button", { name: "Profil" }).first().click();

  await page
    .getByRole("button", { name: "Tüm cihazlardan çıkış yap", exact: true })
    .click();

  await expect(page.getByPlaceholder("ornek@email.com")).toBeVisible({
    timeout: 15_000,
  });

  const res = await fetch(`${API}/auth/me`, {
    headers: { Authorization: `Bearer ${account.accessToken}` },
  });
  expect(res.status).toBe(401);
});
