import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import DocumentBody from "./DocumentBody";
import { THEMES } from "./themes";

const org = { name: "Acme Works", payment_terms_days: 30, authorised_by: "Jane Boss" };

const doc = (over = {}) => ({
  id: "INV-9", payment_status: "unpaid", currency: "KES", exchange_rate: "1",
  created_at: "2026-12-01T00:00:00Z", due_date: "2026-12-31T00:00:00Z",
  client: { name: "Jane Wanjiru", email: "jane@example.com" },
  items: [{ id: 1, description: "Website design", quantity: "1", unit_price: "1000", line_total: "1000" }],
  charges: [], subtotal: "1000", total_discount: "0", charges_total: "0", discount_pct: "0",
  wht_pct: "0", wht_amount: "0", deposit_amount: "0", vat_amount: "0",
  grand_total: "1000", amount_paid: "0", amount_credited: "0", balance_due: "1000",
  payment_instructions: null, notes: null,
  ...over,
});

describe.each(Object.keys(THEMES))("DocumentBody (%s)", (id) => {
  const theme = THEMES[id];
  const view = (d, type = "invoice", o = org) => render(<DocumentBody doc={d} org={o} type={type} theme={theme} />);

  it("shows the client, the line items and the grand total", () => {
    view(doc());
    expect(screen.getByText("Jane Wanjiru")).toBeInTheDocument();
    expect(screen.getByText("Website design")).toBeInTheDocument();
    expect(screen.getByText("Grand Total")).toBeInTheDocument();
  });

  it("shows charges, withholding tax and what is payable only when they exist", () => {
    const { unmount } = view(doc());
    expect(screen.queryByText(/WHT/)).not.toBeInTheDocument();
    expect(screen.queryByText("Amount Payable")).not.toBeInTheDocument();
    unmount();

    view(doc({ charges: [{ id: 1, description: "Transport", amount: "200" }], charges_total: "200", wht_pct: "5", wht_amount: "50" }));
    expect(screen.getByText("Transport")).toBeInTheDocument();
    expect(screen.getByText("Other charges")).toBeInTheDocument();
    expect(screen.getByText(/WHT \(5%\)/)).toBeInTheDocument();
    expect(screen.getByText("Amount Payable")).toBeInTheDocument();
  });

  it("shows notes, the eTIMS block and payment instructions on an unpaid invoice", () => {
    view(doc({ notes: "Thanks!", etims_cu_invoice_no: "CU123" }));
    expect(screen.getByText("Thanks!")).toBeInTheDocument();
    expect(screen.getByText("CU123")).toBeInTheDocument();
    expect(screen.getByText("Payment Instructions")).toBeInTheDocument();
  });

  it("has no payment instructions once paid, and shows how it was paid", () => {
    view(doc({ payment_status: "paid", payment_detail: { payment_method: "mpesa", payment_date: "2026-12-05T00:00:00Z", mpesa_receipt_number: "QWE1" } }));
    expect(screen.queryByText("Payment Instructions")).not.toBeInTheDocument();
    expect(screen.getByText("Payment Received")).toBeInTheDocument();
    expect(screen.getByText("QWE1")).toBeInTheDocument();
  });

  it("shows the balance on a part-paid invoice", () => {
    view(doc({ payment_status: "partial", amount_paid: "400", balance_due: "600" }));
    expect(screen.getByText("Balance Due")).toBeInTheDocument();
    expect(screen.getByText("Partial Payment Received")).toBeInTheDocument();
  });

  it("shows the signature block on a quotation with an authorised signatory, and never on an invoice", () => {
    const { unmount } = view(doc({ status: "pending" }), "quotation");
    expect(screen.getByText("Authorised Signatory")).toBeInTheDocument();
    unmount();
    view(doc());
    expect(screen.queryByText("Authorised Signatory")).not.toBeInTheDocument();
  });

  it("copes with a very long name and no logo", () => {
    const long = "Extraordinarily Long Business Name And Associates Limited Of Nairobi ".repeat(3);
    view(doc({ client: { name: long } }), "invoice", { ...org, name: long });
    expect(screen.getAllByText(long.trim(), { exact: false }).length).toBeGreaterThan(0);
  });
});
