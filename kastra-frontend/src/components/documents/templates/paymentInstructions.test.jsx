import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import ClassicTemplate from "./ClassicTemplate";
import VividTemplate from "./VividTemplate";
import ExecutiveTemplate from "./ExecutiveTemplate";

const org = { name: "Acme Works", payment_terms_days: 30 };

const invoice = (overrides = {}) => ({
  id: "INV-9",
  payment_status: "unpaid",
  currency: "KES",
  exchange_rate: "1",
  client: { name: "Jane" },
  items: [],
  charges: [],
  subtotal: "0", total_discount: "0", charges_total: "0", discount_pct: "0",
  wht_pct: "0", wht_amount: "0", deposit_amount: "0", vat_amount: "0",
  grand_total: "1000", amount_paid: "0", amount_credited: "0",
  balance_due: "1000", amount_payable: "1000",
  invoice_date: "2026-12-01T00:00:00Z", due_date: "2026-12-31T00:00:00Z",
  payment_instructions: null,
  ...overrides,
});

describe.each([
  ["ClassicTemplate", ClassicTemplate],
  ["VividTemplate", VividTemplate],
  ["ExecutiveTemplate", ExecutiveTemplate],
])("%s payment instructions", (_name, Template) => {
  it("shows the stored text as plain text with the reference filled in", () => {
    const { container } = render(
      <Template org={org} type="invoice" doc={invoice({ payment_instructions: "<b>x</b> {reference}" })} />,
    );
    expect(screen.getByText("<b>x</b> INV-9")).toBeInTheDocument();
    expect(container.querySelector("b")).toBeNull();
    expect(screen.queryByText(/Pay via M-Pesa, Bank Transfer, or Cash/)).not.toBeInTheDocument();
  });

  it("shows the current balance on a part-paid invoice", () => {
    render(
      <Template
        org={org}
        type="invoice"
        doc={invoice({ payment_status: "partial", amount_paid: "400", balance_due: "600", payment_instructions: "Owing {balance}" })}
      />,
    );
    expect(screen.getByText("Owing KSh 600.00")).toBeInTheDocument();
  });

  it("keeps the built-in wording when the invoice has no text of its own", () => {
    render(<Template org={org} type="invoice" doc={invoice()} />);
    expect(screen.getByText(/Pay via M-Pesa, Bank Transfer, or Cash\./)).toBeInTheDocument();
  });
});
