import { renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { useAdminManifest } from "./useAdminManifest";

function seedHead() {
  document.head.innerHTML = `
    <link rel="manifest" href="/manifest.json" />
    <meta name="theme-color" content="#16a34a" />
    <meta name="apple-mobile-web-app-title" content="Kastra" />
  `;
}
const manifestHref = () => document.head.querySelector('link[rel="manifest"]')?.getAttribute("href");
const themeColor = () => document.head.querySelector('meta[name="theme-color"]')?.getAttribute("content");
const appTitle = () => document.head.querySelector('meta[name="apple-mobile-web-app-title"]')?.getAttribute("content");

beforeEach(seedHead);
afterEach(() => { document.head.innerHTML = ""; });

describe("useAdminManifest", () => {
  it("points the page at the admin manifest while mounted", () => {
    renderHook(() => useAdminManifest());

    expect(manifestHref()).toBe("/manifest-admin.json");
    expect(themeColor()).toBe("#111827");
    expect(appTitle()).toBe("Kastra Admin");
  });

  it("puts the business app manifest back on unmount", () => {
    const { unmount } = renderHook(() => useAdminManifest());
    unmount();

    expect(manifestHref()).toBe("/manifest.json");
    expect(themeColor()).toBe("#16a34a");
    expect(appTitle()).toBe("Kastra");
  });

  it("restores the business app, not the admin one, when pwa-boot.js already switched the tags", () => {
    document.head.innerHTML = `
      <link rel="manifest" href="/manifest-admin.json" />
      <meta name="theme-color" content="#111827" />
      <meta name="apple-mobile-web-app-title" content="Kastra Admin" />
    `;
    const { unmount } = renderHook(() => useAdminManifest());
    expect(manifestHref()).toBe("/manifest-admin.json");

    unmount();
    expect(manifestHref()).toBe("/manifest.json");
    expect(themeColor()).toBe("#16a34a");
    expect(appTitle()).toBe("Kastra");
  });

  it("works when the page has no manifest tags, and leaves none behind", () => {
    document.head.innerHTML = "";
    const { unmount } = renderHook(() => useAdminManifest());
    expect(manifestHref()).toBe("/manifest-admin.json");

    unmount();
    expect(document.head.querySelector('link[rel="manifest"]')).toBeNull();
    expect(document.head.querySelector('meta[name="theme-color"]')).toBeNull();
  });
});
