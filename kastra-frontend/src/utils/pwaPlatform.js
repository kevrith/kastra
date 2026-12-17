/** True when the page is already running as an installed app. */
export function isStandalone() {
  return (
    window.matchMedia?.("(display-mode: standalone)").matches === true ||
    window.navigator.standalone === true
  );
}

/** iPhone and iPad browsers never fire an install prompt; people install from the Share menu. */
export function isIos() {
  return /iPad|iPhone|iPod/.test(window.navigator.userAgent);
}
