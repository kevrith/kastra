import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor, act } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithRouter } from "../../test/utils";
import InvoiceCreate from "./InvoiceCreate";

vi.mock("../../api/invoices", () => ({ createInvoice: vi.fn() }));
vi.mock("../../api/clients", () => ({ getClients: vi.fn(), createClient: vi.fn() }));
vi.mock("../../api/organization", () => ({ getOrganization: vi.fn() }));
vi.mock("../../api/ai", () => ({ suggestItems: vi.fn() }));
vi.mock("../../api/ocr", () => ({ scanReceipt: vi.fn() }));
vi.mock("../../api/products", () => ({ getProducts: vi.fn().mockResolvedValue({ data: [] }) }));

import { createInvoice } from "../../api/invoices";
import { getClients } from "../../api/clients";
import { getOrganization } from "../../api/organization";

const DEFAULT_TEXT = "M-Pesa Till: 98765\nUse reference: {reference}";
const orgWithDefault = { data: { data: { payment_terms_days: 30, payment_instructions_default: DEFAULT_TEXT } } };

beforeEach(() => {
  vi.clearAllMocks();
  getClients.mockResolvedValue({ data: { data: [{ id: "c1", name: "Acme Corp" }] } });
  getOrganization.mockResolvedValue(orgWithDefault);
  createInvoice.mockResolvedValue({ data: { data: { id: "INV-1" } } });
});

const box = () => screen.getByRole("textbox", { name: /payment instructions for this invoice/i });

async function fillAndSubmit(user) {
  await user.selectOptions((await screen.findAllByRole("combobox"))[0], "c1");
  await user.type(screen.getByPlaceholderText(/^Description/), "Work");
  await user.type(screen.getByPlaceholderText("Sell Price"), "100");
  await user.click(screen.getByRole("button", { name: /create invoice/i }));
}

describe("InvoiceCreate payment instructions", () => {
  it("starts from the organization's default text", async () => {
    renderWithRouter(<InvoiceCreate />);
    await waitFor(() => expect(box()).toHaveValue(DEFAULT_TEXT));
  });

  it("sends the default text when the box is left alone", async () => {
    const user = userEvent.setup();
    renderWithRouter(<InvoiceCreate />);
    await waitFor(() => expect(box()).toHaveValue(DEFAULT_TEXT));
    await fillAndSubmit(user);
    await waitFor(() => expect(createInvoice).toHaveBeenCalled());
    expect(createInvoice.mock.calls[0][0].payment_instructions).toBe(DEFAULT_TEXT);
  });

  it("sends an empty string when the box is cleared, meaning the built-in wording", async () => {
    const user = userEvent.setup();
    renderWithRouter(<InvoiceCreate />);
    await waitFor(() => expect(box()).toHaveValue(DEFAULT_TEXT));
    await user.clear(box());
    await fillAndSubmit(user);
    await waitFor(() => expect(createInvoice).toHaveBeenCalled());
    expect(createInvoice.mock.calls[0][0].payment_instructions).toBe("");
  });

  it("does not overwrite what the user typed when the organization arrives late", async () => {
    let resolveOrg;
    getOrganization.mockReturnValue(new Promise((res) => { resolveOrg = res; }));
    const user = userEvent.setup();
    renderWithRouter(<InvoiceCreate />);
    await user.type(box(), "Pay cash on site");
    await act(async () => { resolveOrg(orgWithDefault); });
    expect(box()).toHaveValue("Pay cash on site");
  });
});
