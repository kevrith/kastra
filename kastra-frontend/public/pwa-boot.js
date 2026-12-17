/*
 * Runs before the app loads (a plain script in <head>, after the manifest tags).
 *
 * On the super admin dashboard it points the page at the admin manifest at once, so the
 * browser judges installability against "Kastra Admin" instead of the business app, and it
 * keeps the browser's install offer so the dashboard's Install button can use it even if the
 * offer arrives before the dashboard has finished loading.
 *
 * It is an external file because the Content-Security-Policy only allows scripts from this
 * site (plus one hash for the structured data), and editing an inline script would need that
 * hash regenerated.
 */
(function () {
  var path = window.location.pathname;
  if (path !== "/superadmin" && path.indexOf("/superadmin/") !== 0) return;

  var manifest = document.querySelector('link[rel="manifest"]');
  if (manifest) manifest.setAttribute("href", "/manifest-admin.json");
  var theme = document.querySelector('meta[name="theme-color"]');
  if (theme) theme.setAttribute("content", "#111827");
  var title = document.querySelector('meta[name="apple-mobile-web-app-title"]');
  if (title) title.setAttribute("content", "Kastra Admin");

  window.addEventListener("beforeinstallprompt", function (event) {
    event.preventDefault();
    window.__kastraInstallPrompt = event;
    window.dispatchEvent(new Event("kastra:installprompt"));
  });
})();
