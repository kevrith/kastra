import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { renderWithRouter } from "../../test/utils";
import PaystackVerify from "./PaystackVerify";

vi.mock("../../api/portal", () => ({ verifyPaystackPayment: vi.fn() }));
import { verifyPaystackPayment } from "../../api/portal";

function renderPage() {
  return renderWithRouter(
    <Routes><Route path="/paystack/verify" element={<PaystackVerify />} /></Routes>,
    { route: "/paystack/verify?reference=ref_1" },
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  sessionStorage.clear();
  verifyPaystackPayment.mockResolvedValue({
    data: { status: "paid", invoice_id: "INV-2026-001", amount: "500.00", business_name: "Acme" },
  });
});

describe("PaystackVerify invoice link", () => {
  it("keeps the secret code and the back link the client came with", async () => {
    sessionStorage.setItem("paystack_pay_code", "abc123");
    sessionStorage.setItem("paystack_back_url", "/portal/x");
    renderPage();

    const link = await screen.findByRole("link", { name: /view invoice \/ receipt/i });
    expect(link).toHaveAttribute("href", "/pay/INV-2026-001?back=%2Fportal%2Fx&t=abc123");
  });

  it("keeps the secret code when there is no back link", async () => {
    sessionStorage.setItem("paystack_pay_code", "abc123");
    renderPage();

    const link = await screen.findByRole("link", { name: /view invoice \/ receipt/i });
    expect(link).toHaveAttribute("href", "/pay/INV-2026-001?t=abc123");
  });

  it("links without a code when none was stored (older links)", async () => {
    renderPage();

    const link = await screen.findByRole("link", { name: /view invoice \/ receipt/i });
    expect(link).toHaveAttribute("href", "/pay/INV-2026-001");
  });
});
