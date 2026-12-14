import { expect, test } from "./fixtures";

test("register, logout and login again through the UI", async ({ page }) => {
  const email = `ui-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;
  const password = "e2e-password-123";

  await page.goto("/");
  await page.evaluate(() => sessionStorage.clear());
  await page.reload();

  await expect(page.getByPlaceholder("ornek@email.com")).toBeVisible();
  await page.getByRole("button", { name: "Kayıt ol" }).first().click();
  await page.getByPlaceholder("ornek@email.com").fill(email);
  await page.getByPlaceholder("En az 8 karakter").fill(password);
  await page.keyboard.press("Enter");

  await expect(page.getByRole("button", { name: "Profil" }).first()).toBeVisible({
    timeout: 15_000,
  });

  await page.getByRole("button", { name: "Çıkış yap", exact: true }).click();
  await expect(page.getByPlaceholder("ornek@email.com")).toBeVisible({
    timeout: 15_000,
  });

  await page.getByRole("button", { name: "Giriş yap" }).first().click();
  await page.getByPlaceholder("ornek@email.com").fill(email);
  await page.getByPlaceholder("En az 8 karakter").fill(password);
  await page.keyboard.press("Enter");

  await expect(page.getByRole("button", { name: "Profil" }).first()).toBeVisible({
    timeout: 15_000,
  });
});

test("wrong password keeps the user on the auth screen", async ({ page, account }) => {
  await page.goto("/");
  await page.evaluate(() => sessionStorage.clear());
  await page.reload();

  await page.getByPlaceholder("ornek@email.com").fill(account.email);
  await page.getByPlaceholder("En az 8 karakter").fill("wrong-password-1");
  await page.keyboard.press("Enter");

  await expect(page.getByPlaceholder("ornek@email.com")).toBeVisible();
  await expect(page.getByRole("button", { name: "Profil" })).toHaveCount(0);
});
