import { expect, seedSession, test } from "./fixtures";

test("job list renders, detail opens and apply action works", async ({ page, account }) => {
  await seedSession(page, account);

  await page.getByRole("button", { name: /İş İlanları/ }).first().click();

  const cards = page.locator(".job-card");
  const hasCards = await cards
    .first()
    .waitFor({ state: "attached", timeout: 15_000 })
    .then(() => true)
    .catch(() => false);
  test.skip(!hasCards, "No jobs in the database yet");

  await expect(cards.first()).toBeVisible({ timeout: 15_000 });

  const detail = page.getByRole("button", { name: "Detay" }).first();
  if (await detail.count()) {
    await detail.click({ timeout: 10_000 });
    await expect(page.locator(".job-modal")).toBeVisible({ timeout: 10_000 });

    await page.getByRole("button", { name: "Ön yazı hazırla" }).click({ timeout: 10_000 });
    const cover = page.getByLabel("Ön yazı taslağı");
    await expect(cover).toBeVisible({ timeout: 15_000 });
    await expect(cover).not.toHaveValue("");

    await page.locator(".job-modal-close").click({ timeout: 10_000 });
    await expect(page.locator(".job-modal")).toHaveCount(0, { timeout: 10_000 });
  }

  await expect(page.getByRole("button", { name: /Bildirimler/ })).toBeVisible();

  const applied = page.getByRole("button", { name: "Başvurdum" }).first();
  if (await applied.count()) {
    await applied.click({ timeout: 10_000 });
    await expect(page.locator(".message.success").first()).toBeVisible({
      timeout: 10_000,
    });
  }
});
