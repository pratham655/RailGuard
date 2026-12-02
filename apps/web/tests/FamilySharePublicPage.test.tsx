import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import React from "react";
import FamilySharePublicPage from "../app/share/[token]/page";
import * as api from "../lib/api";

vi.mock("next/navigation", () => ({
  useParams: () => ({ token: "tok_test_123" }),
}));

describe("FamilySharePublicPage", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders honest UNAVAILABLE state without fabricated station or delay defaults", async () => {
    vi.spyOn(api, "getPublicFamilyTracking").mockResolvedValueOnce({
      share_token: "tok_test_123",
      train_number: "12951",
      train_name: "New Delhi Tejas Rajdhani Express",
      boarding_station: "MMCT",
      destination_station: "NDLS",
      current_status: "UNAVAILABLE",
      current_station: null,
      destination_eta: null,
      current_delay_minutes: null,
      last_reported_time_utc: null,
      expires_at_utc: "2026-12-03T12:00:00Z",
      is_active: true,
      is_stale: false,
      unavailable_reason: "RATE_LIMITED",
      data_freshness: "UNAVAILABLE",
      privacy_notice: "Passenger-controlled live journey sharing.",
    });

    render(<FamilySharePublicPage />);

    await waitFor(() => {
      expect(screen.getByText(/Live station position currently unavailable/i)).toBeDefined();
      expect(screen.getByText("Unavailable")).toBeDefined();
      expect(screen.queryByText(/On Time/i)).toBeNull();
      expect(screen.queryByText(/08:32 Tomorrow/i)).toBeNull();
    });
  });

  it("renders expired or revoked link notice cleanly when API returns null", async () => {
    vi.spyOn(api, "getPublicFamilyTracking").mockResolvedValueOnce(null);
    render(<FamilySharePublicPage />);

    await waitFor(() => {
      expect(screen.getByText(/Sharing Link Inactive or Expired/i)).toBeDefined();
    });
  });
});
