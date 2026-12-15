import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../utils/downloadBlob", () => ({ downloadBlob: vi.fn() }));
import { downloadBlob } from "../utils/downloadBlob";
import { usePdfDownload, PDF_ERROR_MESSAGE } from "./usePdfDownload";

beforeEach(() => downloadBlob.mockClear());

describe("usePdfDownload", () => {
  it("fetches the PDF and saves it under the given filename", async () => {
    const blob = new Blob(["pdf"]);
    const fetcher = vi.fn().mockResolvedValue({ data: blob });
    const { result } = renderHook(() => usePdfDownload(fetcher, "QT-1.pdf"));

    await act(() => result.current.download());

    expect(fetcher).toHaveBeenCalledOnce();
    expect(downloadBlob).toHaveBeenCalledWith(blob, "QT-1.pdf");
    expect(result.current.busy).toBe(false);
    expect(result.current.error).toBe("");
  });

  it("shows an error instead of failing silently, and clears it on the next success", async () => {
    const fetcher = vi.fn().mockRejectedValueOnce(new Error("500")).mockResolvedValueOnce({ data: new Blob(["x"]) });
    const { result } = renderHook(() => usePdfDownload(fetcher, "INV-1.pdf"));

    await act(() => result.current.download());
    expect(result.current.error).toBe(PDF_ERROR_MESSAGE);
    expect(result.current.busy).toBe(false);
    expect(downloadBlob).not.toHaveBeenCalled();

    await act(() => result.current.download());
    expect(result.current.error).toBe("");
    expect(downloadBlob).toHaveBeenCalledOnce();
  });

  it("is busy while the request is in flight", async () => {
    let resolve;
    const fetcher = vi.fn(() => new Promise((r) => { resolve = r; }));
    const { result } = renderHook(() => usePdfDownload(fetcher, "a.pdf"));

    let pending;
    act(() => { pending = result.current.download(); });
    expect(result.current.busy).toBe(true);

    await act(async () => { resolve({ data: new Blob(["x"]) }); await pending; });
    expect(result.current.busy).toBe(false);
  });
});
