import { describe, expect, it } from "vitest";

import type { Application } from "../api";
import { applicationsToCsv } from "./ApplicationsTab";

function makeApplication(
  overrides: Partial<Application> = {}
): Application {
  return {
    id: "app-1",
    job_id: "job-1",
    job_title: "Backend Developer",
    company: "Acme",
    application_url: "https://example.com/jobs/1",
    source: "arbeitnow",
    status: "applied",
    notes: null,
    applied_at: "2026-12-01T10:00:00Z",
    follow_up_at: null,
    created_at: "2026-11-30T09:00:00Z",
    updated_at: "2026-12-01T10:00:00Z",
    events: [],
    ...overrides,
  } as Application;
}

describe("applicationsToCsv", () => {
  it("includes localized header and status", () => {
    const csv = applicationsToCsv([makeApplication()]);

    expect(csv.startsWith('"Başlık","Şirket","Durum"')).toBe(true);
    expect(csv).toContain('"Backend Developer"');
    expect(csv).toContain('"Başvuruldu"');
    expect(csv).toContain('"2026-12-01"');
  });

  it("escapes quotes, commas and newlines in notes", () => {
    const csv = applicationsToCsv([
      makeApplication({ notes: 'He said "hi", then left\nbye' }),
    ]);

    expect(csv).toContain('"He said ""hi"", then left\nbye"');
  });

  it("returns only the header for an empty list", () => {
    const csv = applicationsToCsv([]);

    expect(csv.split("\n")).toHaveLength(1);
    expect(csv.startsWith('"Başlık"')).toBe(true);
  });
});
