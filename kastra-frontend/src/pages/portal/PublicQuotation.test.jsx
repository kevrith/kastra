import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { renderWithRouter } from "../../test/utils";
import PublicQuotation from "./PublicQuotation";

vi.mock("../../api/portal", () => ({
  getPublicQuotation: vi.fn(),
  respondToQuotation: vi.fn(),
  publicQuotationPdfUrl: (id, code) => `https://api.test/api/portal/q/${id}/pdf?t=${code}`,
}));

import { getPublicQuotation } from "../../api/portal";

const quotation = (over = {}) => ({
  id: "QT-2026-001",
  business_name: "Acme Works",
  business_phone: "0700000000",
  business_email: "acme@example.com",
  client_name: "Jane",
  notes: null,
  subtotal: "50000.00",
  vat_amount: "0.00",
  charges_total: "0.00",
  total_discount: "0.00",
  discount_pct: "0",
  wht_pct: "0",
  wht_amount: "0.00",
  grand_total: "50000.00",
  status: "pending",
  is_expired: false,
  expires_at: "2099-01-01T00:00:00Z",
  created_at: "2026-12-01T00:00:00Z",
  items: [],
  charges: [],
  ...over,
});

function renderPage(query = "?t=abc123") {
  return renderWithRouter(
    <Routes><Route path="/portal/q/:quotationId" element={<PublicQuotation />} /></Routes>,
    { route: `/portal/q/QT-2026-001${query}` },
  );
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe("PublicQuotation", () => {
  it("shows a lapsed quotation as Expired, not Draft, and tells the client who to contact", async () => {
    getPublicQuotation.mockResolvedValue({ data: quotation({ status: "expired", expires_at: "2026-11-01T00:00:00Z" }) });

    renderPage();

    expect(await screen.findByText(/has expired/i)).toBeInTheDocument();
    expect(screen.getByText(/contact Acme Works to have it reopened/i)).toBeInTheDocument();
    expect(screen.queryByText("Draft")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /accept/i })).not.toBeInTheDocument();
  });

  it("links the client straight to the server PDF so the file is named after the quotation number", async () => {
    getPublicQuotation.mockResolvedValue({ data: quotation() });

    renderPage();

    const link = await screen.findByRole("link", { name: /download pdf/i });
    expect(link).toHaveAttribute("href", "https://api.test/api/portal/q/QT-2026-001/pdf?t=abc123");
  });

  it("offers the PDF even when the quotation can no longer be accepted", async () => {
    getPublicQuotation.mockResolvedValue({ data: quotation({ status: "accepted" }) });

    renderPage();

    expect(await screen.findByRole("link", { name: /download pdf/i })).toBeInTheDocument();
  });

  it("offers no PDF link on an older link that has no secret code, but the page still works", async () => {
    getPublicQuotation.mockResolvedValue({ data: quotation() });

    renderPage("");

    expect(await screen.findByRole("button", { name: /accept quotation/i })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /download pdf/i })).not.toBeInTheDocument();
  });
});
