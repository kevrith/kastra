import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useAdminInstall } from "./useAdminInstall";

function offer() {
  const event = new Event("beforeinstallprompt", { cancelable: true });
  event.prompt = vi.fn();
  event.userChoice = Promise.resolve({ outcome: "accepted" });
  return event;
}

afterEach(() => { delete window.__kastraInstallPrompt; });

describe("useAdminInstall", () => {
  it("cannot install until the browser makes an offer", () => {
    const { result } = renderHook(() => useAdminInstall());
    expect(result.current.canInstall).toBe(false);
  });

  it("picks up an offer that arrived before the dashboard loaded", () => {
    window.__kastraInstallPrompt = offer();
    const { result } = renderHook(() => useAdminInstall());
    expect(result.current.canInstall).toBe(true);
  });

  it("picks up an offer announced by the boot script", () => {
    const { result } = renderHook(() => useAdminInstall());
    act(() => {
      window.__kastraInstallPrompt = offer();
      window.dispatchEvent(new Event("kastra:installprompt"));
    });
    expect(result.current.canInstall).toBe(true);
  });

  it("picks up the native event when the boot script did not run", () => {
    const { result } = renderHook(() => useAdminInstall());
    const native = offer();
    act(() => { window.dispatchEvent(native); });
    expect(native.defaultPrevented).toBe(true);
    expect(result.current.canInstall).toBe(true);
  });

  it("shows the install dialog, then drops the offer", async () => {
    const native = offer();
    window.__kastraInstallPrompt = native;
    const { result } = renderHook(() => useAdminInstall());

    await act(() => result.current.promptInstall());

    expect(native.prompt).toHaveBeenCalledOnce();
    expect(result.current.canInstall).toBe(false);
    expect(window.__kastraInstallPrompt).toBeNull();
  });

  it("drops the offer once the app is installed", () => {
    window.__kastraInstallPrompt = offer();
    const { result } = renderHook(() => useAdminInstall());
    act(() => { window.dispatchEvent(new Event("appinstalled")); });
    expect(result.current.canInstall).toBe(false);
  });
});
