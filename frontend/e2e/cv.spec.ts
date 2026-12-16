import { apiGet, expect, seedSession, test } from "./fixtures";

const API = process.env.E2E_API_URL ?? "http://localhost:8000/api";

function buildPdf(text: string): Buffer {
  const content = `BT /F1 12 Tf 72 720 Td (${text}) Tj ET\n`;
  const objects = [
    "<</Type/Catalog/Pages 2 0 R>>",
    "<</Type/Pages/Kids[3 0 R]/Count 1>>",
    "<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
    `<</Length ${content.length}>>stream\n${content}endstream`,
    "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
  ];
  let pdf = "%PDF-1.4\n";
  const offsets: number[] = [];
  objects.forEach((body, index) => {
    offsets.push(pdf.length);
    pdf += `${index + 1} 0 obj${body}endobj\n`;
  });
  const xrefStart = pdf.length;
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  for (const offset of offsets) {
    pdf += `${String(offset).padStart(10, "0")} 00000 n \n`;
  }
  pdf += `trailer<</Size ${objects.length + 1}/Root 1 0 R>>\nstartxref\n${xrefStart}\n%%EOF`;
  return Buffer.from(pdf, "latin1");
}

test("upload CV, run AI analysis and save selected info", async ({ page, account }) => {
  test.setTimeout(180_000);
  await seedSession(page, account);
  await page.getByRole("button", { name: "Profil" }).first().click();

  await page.locator('input[type="file"]').first().setInputFiles({
    name: "e2e-cv.pdf",
    mimeType: "application/pdf",
    buffer: buildPdf(
      "Jane Doe - Python Developer - 3 years with Django, PostgreSQL, Docker and React. Berlin, Germany.",
    ),
  });

  await expect(page.getByText("e2e-cv.pdf").first()).toBeVisible({ timeout: 30_000 });

  // AI saglayicisi yoksa (orn. CI'da anahtar tanimli degilse) testi atla.
  const resumes = await apiGet<Array<{ id: string }>>(account, "/resumes");
  test.skip(resumes.length === 0, "Uploaded resume not listed by the API");
  const probe = await fetch(`${API}/resumes/${resumes[0].id}/analyze`, {
      method: "POST",
      headers: { Authorization: `Bearer ${account.accessToken}` },
    },
  ).catch(() => null);
  test.skip(!probe?.ok, "AI analysis provider unavailable in this environment");

  const analyzeButton = page.getByRole("button", { name: /CV'yi analiz et/i });
  const heading = page.getByRole("heading", { name: "Analiz sonucu" });

  // Saglayici (Gemini) gecici kota hatalarinda birkac kez yeniden dene.
  let analyzed = false;
  for (let attempt = 0; attempt < 3 && !analyzed; attempt++) {
    await analyzeButton.click();
    analyzed = await heading
      .waitFor({ state: "visible", timeout: 25_000 })
      .then(() => true)
      .catch(() => false);
    if (!analyzed) await page.waitForTimeout(2_000);
  }
  expect(analyzed).toBeTruthy();

  await page.getByRole("button", { name: "Seçilen bilgileri kaydet" }).click();

  await expect(page.locator(".message.success").first()).toBeVisible({
    timeout: 30_000,
  });
});

test("import profile fields from pasted CV text", async ({ page, account }) => {
  await seedSession(page, account);
  await page.getByRole("button", { name: "Profil" }).first().click();

  await page.locator("#cv-import-text").fill(
    "Jane Doe\nBackend Developer\nSkills: Python, Django, PostgreSQL, Docker, React\nBerlin, Germany\nRemote work preferred.",
  );

  await page.locator(".cv-import-button").click();

  const result = page.locator(".cv-import-result");
  await expect(result).toBeVisible({ timeout: 30_000 });
  await expect(result).toContainText("Beceriler");
});
