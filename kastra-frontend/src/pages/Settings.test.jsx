import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithRouter } from "../test/utils";
import Settings from "./Settings";

vi.mock("../context/AuthContext", () => ({
  useAuth: () => ({ user: { role: "admin", email: "owner@example.com" }, logout: vi.fn() }),
}));
vi.mock("../api/axios", () => ({ default: { get: vi.fn().mockResolvedValue({ data: {} }), post: vi.fn(), put: vi.fn() } }));
vi.mock("../api/organization", () => ({ getOrganization: vi.fn(), updateOrganization: vi.fn() }));
vi.mock("../api/invoices", () => ({ testEtimsConnection: vi.fn() }));
vi.mock("../api/subscriptions", () => ({ getMyPlan: vi.fn().mockResolvedValue({ data: { data: {} } }) }));
vi.mock("../api/auth", () => ({ exportMyData: vi.fn(), deleteMyAccount: vi.fn() }));
vi.mock("../components/settings/TwoFactorSection", () => ({ default: () => null }));

import { getOrganization, updateOrganization } from "../api/organization";

beforeEach(() => {
  vi.clearAllMocks();
  getOrganization.mockResolvedValue({ data: { data: { name: "Acme Works", payment_till: "98765", payment_bank_name: null } } });
  updateOrganization.mockResolvedValue({ data: { data: {} } });
});

describe("Settings payment instructions", () => {
  it("shows the saved till number", async () => {
    renderWithRouter(<Settings />);
    await waitFor(() => expect(screen.getByLabelText("M-Pesa Till")).toHaveValue("98765"));
  });

  it("saves the typed Paybill together with the rest of the business profile", async () => {
    const user = userEvent.setup();
    renderWithRouter(<Settings />);
    await waitFor(() => expect(screen.getByLabelText("M-Pesa Till")).toHaveValue("98765"));
    await user.type(screen.getByLabelText("M-Pesa Paybill"), "123456");
    await user.type(screen.getByLabelText("Extra text"), "Call first");
    await user.click(screen.getByRole("button", { name: /save business profile/i }));
    await waitFor(() => expect(updateOrganization).toHaveBeenCalled());
    expect(updateOrganization).toHaveBeenCalledWith(
      expect.objectContaining({ payment_paybill: "123456", payment_till: "98765", payment_extra_text: "Call first", payment_bank_name: "" }),
    );
  });
});
