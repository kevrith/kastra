import { describe, expect, it } from "vitest";
import { fillPaymentInstructions, resolvePaymentInstructions } from "./paymentInstructions";

describe("fillPaymentInstructions", () => {
  it("fills both placeholders, every time they appear, and leaves other braces alone", () => {
    expect(fillPaymentInstructions("Pay {balance} ref {reference} {reference} {other}", "INV-1", "KSh 500.00"))
      .toBe("Pay KSh 500.00 ref INV-1 INV-1 {other}");
  });
});

describe("resolvePaymentInstructions", () => {
  it.each([undefined, null, "", "   "])("returns null when the invoice has no text of its own (%j)", (text) => {
    expect(resolvePaymentInstructions({ id: "INV-9", payment_instructions: text })).toBeNull();
  });

  it("fills the reference and the current balance in the invoice currency", () => {
    const doc = { id: "INV-9", balance_due: "250.00", currency: "KES", payment_instructions: "Ref {reference}, owe {balance}" };
    expect(resolvePaymentInstructions(doc)).toBe("Ref INV-9, owe KSh 250.00");
  });

  it("uses the invoice currency symbol", () => {
    const doc = { id: "INV-9", balance_due: "10", currency: "USD", payment_instructions: "owe {balance}" };
    expect(resolvePaymentInstructions(doc)).toBe("owe $ 10.00");
  });
});
