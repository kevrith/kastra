import { useCallback, useEffect, useState } from "react";

/**
 * Holds the browser's "install this app" offer for the super admin dashboard.
 *
 * public/pwa-boot.js keeps the offer on `window.__kastraInstallPrompt` as soon as it arrives,
 * which can be before this runs (the dashboard loads lazily). The native event is also listened
 * for, in case that script did not run.
 */
export function useAdminInstall() {
  const [promptEvent, setPromptEvent] = useState(() => window.__kastraInstallPrompt ?? null);

  useEffect(() => {
    const fromBoot = () => setPromptEvent(window.__kastraInstallPrompt ?? null);
    const fromBrowser = (event) => {
      event.preventDefault();
      window.__kastraInstallPrompt = event;
      setPromptEvent(event);
    };
    const installed = () => {
      window.__kastraInstallPrompt = null;
      setPromptEvent(null);
    };
    window.addEventListener("kastra:installprompt", fromBoot);
    window.addEventListener("beforeinstallprompt", fromBrowser);
    window.addEventListener("appinstalled", installed);
    return () => {
      window.removeEventListener("kastra:installprompt", fromBoot);
      window.removeEventListener("beforeinstallprompt", fromBrowser);
      window.removeEventListener("appinstalled", installed);
    };
  }, []);

  const promptInstall = useCallback(async () => {
    if (!promptEvent) return;
    promptEvent.prompt();
    await promptEvent.userChoice;
    window.__kastraInstallPrompt = null;
    setPromptEvent(null);
  }, [promptEvent]);

  return { canInstall: !!promptEvent, promptInstall };
}
