import { apiGet, apiPost, expect, seedSession, test } from "./fixtures";

interface JobListItem {
  id: string;
  title: string;
}

test("application appears in the applications tab and can be filtered", async ({
  page,
  account,
}) => {
  const jobs = await apiGet<{ items?: JobListItem[] } | JobListItem[]>(
    account,
    "/jobs?limit=1",
  );
  const list = Array.isArray(jobs) ? jobs : jobs.items ?? [];
  test.skip(list.length === 0, "No jobs in the database yet");

  await apiPost(account, "/applications", {
    job_id: list[0].id,
    status: "applied",
  });

  await seedSession(page, account);
  await page.getByRole("button", { name: /Başvurular/ }).first().click();

  await expect(page.locator(".application-card").first()).toBeVisible({
    timeout: 15_000,
  });
  await expect(page.getByRole("button", { name: /CSV/ })).toBeVisible();

  const filter = page.locator(".applications-filters select").first();
  if (await filter.count()) {
    await filter.selectOption("applied");
    await expect(page.locator(".application-card").first()).toBeVisible();
  }

  await page.getByRole("button", { name: "Kanban", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Başvuruldu" })).toBeVisible({
    timeout: 10_000,
  });
  await expect(page.locator(".kanban-card").first()).toBeVisible();
});
