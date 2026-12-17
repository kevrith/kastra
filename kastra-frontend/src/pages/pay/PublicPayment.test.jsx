import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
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
import { initializePaystack } from "../../api/portal";
import userEvent from "@testing-library/user-event";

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

describe("PublicPayment secret code", () => {
  it("sends the secret code when it loads the invoice, so the server can show the email", async () => {
    renderPage("?t=abc123");

    await screen.findByText("INV-2026-001");
    expect(getPublicInvoice).toHaveBeenCalledWith("INV-2026-001", "abc123");
  });

  it("sends no code on an older link", async () => {
    renderPage("");

    await screen.findByText("INV-2026-001");
    expect(getPublicInvoice).toHaveBeenCalledWith("INV-2026-001", null);
  });
});

describe("PublicPayment card email", () => {
  const cardInvoice = { ...invoice, paystack_configured: true };

  it("asks for an email when the server did not send one (no code)", async () => {
    getPublicInvoice.mockResolvedValue({ data: { ...cardInvoice, client_email: null } });
    renderPage("");

    expect(await screen.findByPlaceholderText("your@email.com")).toHaveValue("");
  });

  it("does not ask again when the server sent the email (valid code)", async () => {
    getPublicInvoice.mockResolvedValue({ data: cardInvoice });
    renderPage("?t=abc123");

    await screen.findByText("INV-2026-001");
    expect(screen.queryByPlaceholderText("your@email.com")).not.toBeInTheDocument();
  });

  it("keeps the code for the card-return page before leaving for Paystack", async () => {
    sessionStorage.clear();
    initializePaystack.mockResolvedValue({ data: { authorization_url: "about:blank#paystack" } });
    getPublicInvoice.mockResolvedValue({ data: cardInvoice });
    renderPage("?t=abc123&back=%2Fportal%2Fx");

    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /pay .* by card/i }));

    await waitFor(() => expect(initializePaystack).toHaveBeenCalled());
    expect(sessionStorage.getItem("paystack_pay_code")).toBe("abc123");
    expect(sessionStorage.getItem("paystack_back_url")).toBe("/portal/x");
  });
});

describe("PublicPayment payment instructions", () => {
  it("shows the business's instructions as plain text above the payment options", async () => {
    getPublicInvoice.mockResolvedValue({
      data: { ...invoice, payment_instructions: "<b>Till</b> 98765\nRef INV-2026-001" },
    });
    const { container } = renderPage("?t=abc123");

    expect(await screen.findByText(/<b>Till<\/b> 98765/)).toBeInTheDocument();
    expect(container.querySelector("b")).toBeNull();
    expect(screen.getByText("How to pay")).toBeInTheDocument();
  });

  it("shows nothing extra when the server sent no instructions", async () => {
    renderPage("");

    expect(await screen.findByText("INV-2026-001")).toBeInTheDocument();
    expect(screen.queryByText("How to pay")).not.toBeInTheDocument();
  });

  it("shows no instructions on a paid invoice even if the server sent some", async () => {
    getPublicInvoice.mockResolvedValue({
      data: { ...invoice, payment_status: "paid", payment_instructions: "Till 98765" },
    });
    renderPage("?t=abc123");

    expect(await screen.findByText("Payment Received")).toBeInTheDocument();
    expect(screen.queryByText("How to pay")).not.toBeInTheDocument();
  });
});
