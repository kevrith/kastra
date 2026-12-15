import { describe, expect, it } from "vitest";
import { canReopenQuotation, defaultReopenDate } from "./quotations";

describe("canReopenQuotation", () => {
  it.each([
    [{ status: "expired" }, true],
    [{ status: "declined" }, true],
    [{ status: "pending", is_expired: true }, true],
    [{ status: "pending", is_expired: false }, false],
    [{ status: "pending" }, false],
    [{ status: "draft", is_expired: true }, false],
    [{ status: "accepted" }, false],
    [{ status: "accepted", converted_to_invoice: true }, false],
  ])("%j -> %s", (quotation, expected) => {
    expect(canReopenQuotation(quotation)).toBe(expected);
  });
});

describe("defaultReopenDate", () => {
  const now = new Date("2026-12-15T10:00:00Z");

  it("is today plus the organisation's validity days, as YYYY-MM-DD", () => {
    expect(defaultReopenDate(14, now)).toBe("2026-12-29");
  });

  it("falls back to 30 days when the organisation has no setting", () => {
    expect(defaultReopenDate(undefined, now)).toBe("2027-01-14");
  });
});
