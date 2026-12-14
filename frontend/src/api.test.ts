import { beforeEach, describe, expect, it, vi } from "vitest";

import { getJobMatches, getSimilarJobs } from "./api";

function mockFetch() {
  const fetchMock = vi.fn(async (..._args: unknown[]) => ({
    ok: true,
    status: 200,
    json: async () => ({
      items: [],
      total: 0,
      page: 1,
      page_size: 10,
      total_pages: 0,
    }),
  }));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

beforeEach(() => {
  sessionStorage.clear();
  sessionStorage.setItem("access_token", "test-token");
});

describe("getJobMatches", () => {
  it("builds query with score and tracked filters", async () => {
    const fetchMock = mockFetch();

    await getJobMatches(2, 10, { minScore: 50, hideTracked: true });

    const url = String(fetchMock.mock.calls[0][0]);
    expect(url).toContain("page=2");
    expect(url).toContain("page_size=10");
    expect(url).toContain("min_score=50");
    expect(url).toContain("hide_tracked=true");
    expect(url).not.toContain("min_salary");
  });
});

describe("getSimilarJobs", () => {
  it("requests the similar endpoint with limit", async () => {
    const fetchMock = mockFetch();

    await getSimilarJobs("job-123");

    const url = String(fetchMock.mock.calls[0][0]);
    expect(url).toContain("/jobs/job-123/similar?limit=4");
  });
});
