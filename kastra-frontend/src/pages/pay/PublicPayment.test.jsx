import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { renderWithRouter } from "../../test/utils";
import PublicPayment from "./PublicPayment";

vi.mock("../../api/pay", () => ({
  getPublicInvoice: vi.fn(),
  publicMpesaPay: vi.fn(),
  publicInvoicePdfUrl: (id, code) => `https://api.test/api/pay/${id}/pdf?t=${code}`,
}));
vi.mock("../../api/portal", () => ({ initializePaystack: vi.fn() }));

import { getPublicInvoice } from "../../api/pay";

const invoice = {
  id: "INV-2026-001",
  business_name: "Acme Works",
  client_name: "Jane",
  client_email: "jane@example.com",
  currency: "KES",
  grand_total: "50000.00",
  amount_paid: "0.00",
  balance_due: "50000.00",
  payment_status: "unpaid",
  due_date: null,
  created_at: "2026-12-01T00:00:00Z",
  mpesa_configured: true,
  paystack_configured: false,
};

function renderPage(query) {
  return renderWithRouter(
    <Routes><Route path="/pay/:invoiceId" element={<PublicPayment />} /></Routes>,
    { route: `/pay/INV-2026-001${query}` },
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  getPublicInvoice.mockResolvedValue({ data: invoice });
});

describe("PublicPayment PDF link", () => {
  it("links to the server PDF with the secret code from the link the client opened", async () => {
    renderPage("?t=abc123&amount=500.00");

    const link = await screen.findByRole("link", { name: /download pdf/i });
    expect(link).toHaveAttribute("href", "https://api.test/api/pay/INV-2026-001/pdf?t=abc123");
  });

  it("offers no PDF link on an older link without the code, but the invoice still shows", async () => {
    renderPage("");

    expect(await screen.findByText("INV-2026-001")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /download pdf/i })).not.toBeInTheDocument();
  });
});
