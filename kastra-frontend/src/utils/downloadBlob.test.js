import { afterEach, describe, expect, it, vi } from "vitest";
import { downloadBlob } from "./downloadBlob";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("downloadBlob", () => {
  it("saves the blob under the given filename and releases the object URL", () => {
    const createObjectURL = vi.fn(() => "blob:fake");
    const revokeObjectURL = vi.fn();
    vi.stubGlobal("URL", { createObjectURL, revokeObjectURL });
    let clicked;
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function () {
      clicked = { download: this.download, href: this.href, attached: this.isConnected };
    });
    const blob = new Blob(["x"], { type: "application/pdf" });

    downloadBlob(blob, "QT-1.pdf");

    expect(createObjectURL).toHaveBeenCalledWith(blob);
    expect(clicked).toEqual({ download: "QT-1.pdf", href: "blob:fake", attached: true });
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:fake");
    expect(document.querySelector("a[download]")).toBeNull(); // cleaned up afterwards
  });
});
