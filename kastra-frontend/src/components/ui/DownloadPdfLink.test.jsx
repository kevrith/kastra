import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import DownloadPdfLink from "./DownloadPdfLink";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

function setup() {
  render(<DownloadPdfLink href="https://api.test/api/pay/INV-1/pdf?t=abc" filename="INV-1.pdf" />);
  return screen.getByRole("link", { name: /download pdf/i });
}

describe("DownloadPdfLink", () => {
  it("is a plain link to the server PDF, named after the document", () => {
    const link = setup();

    expect(link).toHaveAttribute("href", "https://api.test/api/pay/INV-1/pdf?t=abc");
    expect(link).toHaveAttribute("download", "INV-1.pdf");
  });

  it("shows that the PDF is being prepared as soon as it is clicked", () => {
    const link = setup();
    // The browser starts the download itself; jsdom would try to navigate, so only watch the click.
    link.addEventListener("click", (e) => e.preventDefault());

    fireEvent.click(link);

    expect(screen.getByRole("link", { name: /preparing pdf/i })).toHaveAttribute("aria-busy", "true");
  });

  it("goes back to normal after a few seconds so it can be used again", () => {
    const link = setup();
    link.addEventListener("click", (e) => e.preventDefault());
    fireEvent.click(link);

    act(() => { vi.advanceTimersByTime(4500); });

    expect(screen.getByRole("link", { name: /download pdf/i })).not.toHaveAttribute("aria-busy", "true");
  });

  it("ignores a second tap while it is preparing, so the client does not get two files", () => {
    const link = setup();
    link.addEventListener("click", (e) => e.preventDefault()); // stand-in for the browser's own download
    fireEvent.click(link);

    const secondTap = new MouseEvent("click", { bubbles: true, cancelable: true });
    fireEvent(screen.getByRole("link", { name: /preparing pdf/i }), secondTap);

    expect(secondTap.defaultPrevented).toBe(true);
  });

  it("lets the first tap through to the browser", () => {
    const link = setup();
    const firstTap = new MouseEvent("click", { bubbles: true, cancelable: true });
    let reachedBrowser;
    // Runs after React's handler (document-level listener): was the click cancelled before it got here?
    document.addEventListener("click", (e) => { reachedBrowser = !e.defaultPrevented; e.preventDefault(); }, { once: true });

    fireEvent(link, firstTap);

    expect(reachedBrowser).toBe(true);
  });
});
