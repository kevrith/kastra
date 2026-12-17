import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import AdminInstallButton from "./AdminInstallButton";

function setUserAgent(ua) {
  vi.spyOn(window.navigator, "userAgent", "get").mockReturnValue(ua);
}
function setStandalone(on) {
  window.matchMedia = (query) => ({ matches: on && query.includes("standalone"), addListener() {}, removeListener() {} });
}

afterEach(() => setStandalone(false));

describe("AdminInstallButton", () => {
  it("offers the install when the browser says the app can be installed", () => {
    const onInstall = vi.fn();
    render(<AdminInstallButton canInstall onInstall={onInstall} />);

    fireEvent.click(screen.getByRole("button", { name: /install kastra admin/i }));

    expect(onInstall).toHaveBeenCalledOnce();
  });

  it("shows nothing when there is no offer and it is not an iPhone", () => {
    setUserAgent("Mozilla/5.0 (Linux; Android 14) Chrome/120");
    const { container } = render(<AdminInstallButton canInstall={false} onInstall={() => {}} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("tells iPhone users to use the Share menu, since iPhones give no install prompt", () => {
    setUserAgent("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Safari/604.1");
    render(<AdminInstallButton canInstall={false} onInstall={() => {}} />);
    expect(screen.getByText(/share, then add to home screen/i)).toBeInTheDocument();
  });

  it("shows nothing once the dashboard is already running as an installed app", () => {
    setStandalone(true);
    const { container } = render(<AdminInstallButton canInstall onInstall={() => {}} />);
    expect(container).toBeEmptyDOMElement();
  });
});
