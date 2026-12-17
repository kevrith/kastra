import { afterEach, beforeEach, describe, expect, it } from "vitest";
import SCRIPT from "../../public/pwa-boot.js?raw";

function runAt(path) {
  window.history.pushState({}, "", path);
  new Function(SCRIPT)();
}
const manifestHref = () => document.head.querySelector('link[rel="manifest"]').getAttribute("href");

beforeEach(() => {
  document.head.innerHTML = `
    <link rel="manifest" href="/manifest.json" />
    <meta name="theme-color" content="#16a34a" />
    <meta name="apple-mobile-web-app-title" content="Kastra" />
  `;
  delete window.__kastraInstallPrompt;
});
afterEach(() => {
  document.head.innerHTML = "";
  window.history.pushState({}, "", "/");
});

describe("public/pwa-boot.js", () => {
  it("switches to the admin manifest on /superadmin", () => {
    runAt("/superadmin");
    expect(manifestHref()).toBe("/manifest-admin.json");
    expect(document.head.querySelector('meta[name="theme-color"]').content).toBe("#111827");
    expect(document.head.querySelector('meta[name="apple-mobile-web-app-title"]').content).toBe("Kastra Admin");
  });

  it("also switches on a path under /superadmin", () => {
    runAt("/superadmin/orgs");
    expect(manifestHref()).toBe("/manifest-admin.json");
  });

  it("leaves the business app alone everywhere else, including look-alike paths", () => {
    for (const path of ["/", "/invoices", "/superadminx"]) {
      document.head.querySelector('link[rel="manifest"]').setAttribute("href", "/manifest.json");
      runAt(path);
      expect(manifestHref()).toBe("/manifest.json");
    }
  });

  it("keeps the browser's install offer for the dashboard and announces it", () => {
    runAt("/superadmin");
    let announced = false;
    window.addEventListener("kastra:installprompt", () => { announced = true; }, { once: true });

    const offer = new Event("beforeinstallprompt", { cancelable: true });
    window.dispatchEvent(offer);

    expect(offer.defaultPrevented).toBe(true);
    expect(window.__kastraInstallPrompt).toBe(offer);
    expect(announced).toBe(true);
  });
});
