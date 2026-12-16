import { expect, seedSession, test } from "./fixtures";

test("profile edit persists after save and reload", async ({ page, account }) => {
  await seedSession(page, account);
  await page.getByRole("button", { name: "Profil" }).first().click();

  const nameInput = page.getByLabel(/Ad soyad/);
  await expect(nameInput).toBeVisible({ timeout: 15_000 });
  // Profile form loads asynchronously (and StrictMode may load twice);
  // wait for the network to settle so the initial load cannot overwrite
  // the value we type afterwards.
  await page.waitForLoadState("networkidle");
  await expect(page.locator(".profile-loading")).toHaveCount(0, { timeout: 15_000 });

  const name = `E2E User ${Date.now()}`;
  await nameInput.fill(name);
  await expect(nameInput).toHaveValue(name);

  const save = page.locator("form.profile-form").getByRole("button", { name: /Profili kaydet/ });
  await save.click();

  await expect(page.getByText(/başarıyla kaydedildi/i).first()).toBeVisible({
    timeout: 10_000,
  });

  await page.reload();
  await page.waitForLoadState("networkidle");
  await page.locator(".dashboard-nav button", { hasText: "Profil" }).first().click();
  await expect(page.locator(".profile-loading")).toHaveCount(0, { timeout: 15_000 });
  await expect(page.getByLabel(/Ad soyad/)).toHaveValue(name, { timeout: 15_000 });
});
