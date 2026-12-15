import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { renderWithRouter } from "../../test/utils";
import PublicQuotation from "./PublicQuotation";

vi.mock("../../api/portal", () => ({
  getPublicQuotation: vi.fn(),
  respondToQuotation: vi.fn(),
  getPublicQuotationPdf: vi.fn(),
}));
vi.mock("../../utils/downloadBlob", () => ({ downloadBlob: vi.fn() }));

import { getPublicQuotation, getPublicQuotationPdf } from "../../api/portal";
import { downloadBlob } from "../../utils/downloadBlob";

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

function renderPage() {
  return renderWithRouter(
    <Routes><Route path="/portal/q/:quotationId" element={<PublicQuotation />} /></Routes>,
    { route: "/portal/q/QT-2026-001" },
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

  it("downloads the PDF for the client", async () => {
    getPublicQuotation.mockResolvedValue({ data: quotation() });
    const blob = new Blob(["%PDF"]);
    getPublicQuotationPdf.mockResolvedValue({ data: blob });

    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: /download pdf/i }));

    await waitFor(() => expect(downloadBlob).toHaveBeenCalledWith(blob, "QT-2026-001.pdf"));
    expect(getPublicQuotationPdf).toHaveBeenCalledWith("QT-2026-001");
  });

  it("offers the PDF even when the quotation can no longer be accepted", async () => {
    getPublicQuotation.mockResolvedValue({ data: quotation({ status: "accepted" }) });

    renderPage();

    expect(await screen.findByRole("button", { name: /download pdf/i })).toBeInTheDocument();
  });

  it("shows an error when the PDF cannot be fetched", async () => {
    getPublicQuotation.mockResolvedValue({ data: quotation() });
    getPublicQuotationPdf.mockRejectedValue(new Error("500"));

    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: /download pdf/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/could not download the pdf/i);
  });
});
