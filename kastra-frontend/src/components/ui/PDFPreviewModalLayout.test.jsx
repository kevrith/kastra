import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import PDFPreviewModal from "./PDFPreviewModal";

function renderOpen() {
  return render(
    <div id="app-root">
      <p>long page behind the preview</p>
      <PDFPreviewModal open onClose={() => {}} title="INV-001 — Tax Invoice" filename="INV-001">
        <p>the invoice</p>
      </PDFPreviewModal>
    </div>,
  );
}

describe("PDFPreviewModal printing", () => {
  it("sits directly under <body>, outside the app, so print can drop the app entirely", () => {
    const { container } = renderOpen();

    const dialog = screen.getByRole("dialog");
    expect(container.contains(dialog)).toBe(false);
    expect(dialog.closest("body > *")).toBe(dialog);
  });

  it("prints by removing everything else from the page, not just hiding it", () => {
    renderOpen();

    const css = [...document.querySelectorAll("style")].map((s) => s.textContent).join("\n");
    // `visibility: hidden` keeps the hidden page's height, so a fixed invoice repeats on every page of it.
    expect(css).toMatch(/body\s*>\s*\*:not\(#kastra-pdf-modal\)\s*\{\s*display:\s*none/);
    expect(css).not.toMatch(/position:\s*fixed/);
  });
});
