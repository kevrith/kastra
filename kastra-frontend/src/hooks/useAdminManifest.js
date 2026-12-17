import { useEffect } from "react";

const ADMIN_MANIFEST = "/manifest-admin.json";
const ADMIN_THEME_COLOR = "#111827";
const ADMIN_TITLE = "Kastra Admin";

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

    const previous = {
      manifest: manifest.getAttribute("href"),
      theme: theme.getAttribute("content"),
      appTitle: appTitle.getAttribute("content"),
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
