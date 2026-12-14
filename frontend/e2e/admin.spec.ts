import { expect, loginViaApi, seedSession, test } from "./fixtures";

const adminEmail = process.env.E2E_ADMIN_EMAIL;
const adminPassword = process.env.E2E_ADMIN_PASSWORD;

test("admin panel renders sources", async ({ page }) => {
  test.skip(
    !adminEmail || !adminPassword,
    "Set E2E_ADMIN_EMAIL / E2E_ADMIN_PASSWORD to run the admin spec",
  );

  const account = await loginViaApi(adminEmail!, adminPassword!);
  await seedSession(page, account);

  await page.getByRole("button", { name: /Yönetim/ }).first().click();
  await expect(page.locator(".admin-table")).toBeVisible({ timeout: 15_000 });
});
