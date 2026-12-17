import { useEffect } from "react";

const ADMIN_MANIFEST = "/manifest-admin.json";
const ADMIN_THEME_COLOR = "#111827";
const ADMIN_TITLE = "Kastra Admin";

// What index.html ships with. public/pwa-boot.js may already have switched the tags to the admin
// values before this runs, so "what was there" cannot be trusted to be the business app's.
const BUSINESS_MANIFEST = "/manifest.json";
const BUSINESS_THEME_COLOR = "#16a34a";
const BUSINESS_TITLE = "Kastra";

function ensure(selector, create) {
  let el = document.head.querySelector(selector);
  if (!el) {
    el = create();
    document.head.appendChild(el);
    el.dataset.addedByAdminManifest = "true";
  }
  return el;
}

/**
 * While the super admin dashboard is mounted, point the page at the admin
 * manifest so "Add to Home Screen" installs a separate "Kastra Admin" app that
 * opens at /superadmin. The normal manifest is put back on unmount, so the
 * business app installs exactly as before.
 */
export function useAdminManifest() {
  useEffect(() => {
    const manifest = ensure('link[rel="manifest"]', () => {
      const el = document.createElement("link");
      el.rel = "manifest";
      return el;
    });
    const theme = ensure('meta[name="theme-color"]', () => {
      const el = document.createElement("meta");
      el.name = "theme-color";
      return el;
    });
    const appTitle = ensure('meta[name="apple-mobile-web-app-title"]', () => {
      const el = document.createElement("meta");
      el.name = "apple-mobile-web-app-title";
      return el;
    });

    const original = (el, attr, adminValue, businessValue) => {
      const value = el.getAttribute(attr);
      return value === adminValue ? businessValue : value;
    };
    const previous = {
      manifest: original(manifest, "href", ADMIN_MANIFEST, BUSINESS_MANIFEST),
      theme: original(theme, "content", ADMIN_THEME_COLOR, BUSINESS_THEME_COLOR),
      appTitle: original(appTitle, "content", ADMIN_TITLE, BUSINESS_TITLE),
    };

    manifest.setAttribute("href", ADMIN_MANIFEST);
    theme.setAttribute("content", ADMIN_THEME_COLOR);
    appTitle.setAttribute("content", ADMIN_TITLE);

    return () => {
      for (const [el, attr, value] of [
        [manifest, "href", previous.manifest],
        [theme, "content", previous.theme],
        [appTitle, "content", previous.appTitle],
      ]) {
        if (el.dataset.addedByAdminManifest) el.remove();
        else if (value === null) el.removeAttribute(attr);
        else el.setAttribute(attr, value);
      }
    };
  }, []);
}
