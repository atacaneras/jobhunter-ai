import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import {
  CompanyAvatar,
  pageWindow,
  scoreTier,
  stripHtml,
} from "./JobsTab";

describe("pageWindow", () => {
  it("shows all pages when total is small", () => {
    expect(pageWindow(1, 5)).toEqual([1, 2, 3, 4, 5]);
    expect(pageWindow(3, 7)).toEqual([1, 2, 3, 4, 5, 6, 7]);
  });

  it("collapses middle ranges with ellipses", () => {
    expect(pageWindow(1, 40)).toEqual([1, 2, "…", 40]);
    expect(pageWindow(20, 40)).toEqual([1, "…", 19, 20, 21, "…", 40]);
    expect(pageWindow(40, 40)).toEqual([1, "…", 39, 40]);
    expect(pageWindow(2, 40)).toEqual([1, 2, 3, "…", 40]);
  });
});

describe("stripHtml", () => {
  it("removes tags and decodes entities", () => {
    const result = stripHtml("<p>Hello <b>World</b></p><p>Next&nbsp;line</p>");
    expect(result).toContain("Hello World");
    expect(result).toContain("Next line");
    expect(result).not.toContain("<");
    expect(result).not.toContain("&nbsp;");
  });

  it("renders list items with bullets", () => {
    const result = stripHtml("<ul><li>One</li><li>Two</li></ul>");
    expect(result).toContain("• One");
    expect(result).toContain("• Two");
  });

  it("handles empty values", () => {
    expect(stripHtml(null)).toBe("");
    expect(stripHtml(undefined)).toBe("");
    expect(stripHtml("")).toBe("");
  });
});

describe("scoreTier", () => {
  it("maps scores to tiers", () => {
    expect(scoreTier(90)).toBe("high");
    expect(scoreTier(55)).toBe("high");
    expect(scoreTier(54)).toBe("mid");
    expect(scoreTier(35)).toBe("mid");
    expect(scoreTier(34)).toBe("low");
    expect(scoreTier(0)).toBe("low");
  });
});

describe("CompanyAvatar", () => {
  it("renders the company initial", () => {
    const { container } = render(<CompanyAvatar company="Acme Corp" />);
    const avatar = container.querySelector(".company-avatar");
    expect(avatar?.textContent).toBe("A");
    expect(avatar?.className).not.toContain("company-avatar-lg");
  });

  it("renders large variant", () => {
    const { container } = render(<CompanyAvatar company="Beta" large />);
    expect(container.querySelector(".company-avatar-lg")).not.toBeNull();
  });
});
