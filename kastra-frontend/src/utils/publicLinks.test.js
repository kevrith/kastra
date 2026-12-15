import { describe, expect, it } from "vitest";
import { withCode } from "./publicLinks";

describe("withCode", () => {
  it("adds the secret code to a plain link", () => {
    expect(withCode("https://app.test/pay/INV-1", "abc")).toBe("https://app.test/pay/INV-1?t=abc");
  });

  it("keeps an existing query (a partial-payment amount) and appends with &", () => {
    expect(withCode("https://app.test/pay/INV-1?amount=500.00", "abc")).toBe(
      "https://app.test/pay/INV-1?amount=500.00&t=abc",
    );
  });

  it("leaves the link alone when there is no code", () => {
    expect(withCode("https://app.test/pay/INV-1", undefined)).toBe("https://app.test/pay/INV-1");
    expect(withCode("https://app.test/pay/INV-1", "")).toBe("https://app.test/pay/INV-1");
  });

  it("URL-encodes the code", () => {
    expect(withCode("/p", "a b&c")).toBe("/p?t=a%20b%26c");
  });
});
