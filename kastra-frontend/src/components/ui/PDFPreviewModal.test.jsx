import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import PDFPreviewModal from "./PDFPreviewModal";

afterEach(() => {
  document.title = "";
});

function open() {
  return render(
    <PDFPreviewModal open onClose={() => {}} title="INV-1 — Tax Invoice" filename="INV-1">
      <div>doc</div>
    </PDFPreviewModal>,
  );
}

describe("PDFPreviewModal print", () => {
  it("prints under the document number so the saved PDF is named after it", async () => {
    document.title = "Kastra — Invoicing & M-Pesa Payments";
    let titleAtPrint;
    window.print = vi.fn(() => { titleAtPrint = document.title; });
    open();

    await userEvent.click(screen.getByRole("button", { name: /print \/ save pdf/i }));

    expect(titleAtPrint).toBe("INV-1");
  });

  it("restores the page title once printing is finished", async () => {
    document.title = "Kastra — Invoicing & M-Pesa Payments";
    window.print = vi.fn();
    open();

    await userEvent.click(screen.getByRole("button", { name: /print \/ save pdf/i }));
    fireEvent(window, new Event("afterprint"));

    expect(document.title).toBe("Kastra — Invoicing & M-Pesa Payments");
  });

  it("restores the page title if the dialog is closed without an afterprint event", async () => {
    document.title = "Kastra — Invoicing & M-Pesa Payments";
    window.print = vi.fn();
    const { unmount } = open();

    await userEvent.click(screen.getByRole("button", { name: /print \/ save pdf/i }));
    unmount();

    expect(document.title).toBe("Kastra — Invoicing & M-Pesa Payments");
  });
});
