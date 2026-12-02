import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import React from "react";
import { JourneyGuardianView } from "../components/PersonalHubViews";
import * as authMod from "../lib/auth";
import * as api from "../lib/api";

function mockAuth(isAuthenticated: boolean) {
  vi.spyOn(authMod, "useOptionalAuth").mockReturnValue({
    user: isAuthenticated
      ? {
          user_id: "u_1",
          email: "passenger@example.in",
          display_name: "Test Passenger",
          preferred_language: "en",
          auth_provider: "local",
          is_email_verified: true,
          notification_preferences: {
            sms_alerts: false,
            whatsapp_alerts: false,
            delay_threshold_minutes: 10,
            arrival_wake_up_lead_minutes: 45,
          },
          accessibility_preferences: {
            wheelchair_assistance_required: false,
            high_contrast_ui: false,
            large_text: false,
          },
          created_at_utc: "2026-12-02T00:00:00Z",
        }
      : null,
    token: isAuthenticated ? "tok_123" : null,
    isLoading: false,
    isAuthenticated,
    login: vi.fn(),
    register: vi.fn(),
    loginWithGoogle: vi.fn(),
    logout: vi.fn(),
    updateProfile: vi.fn(),
    deleteAccount: vi.fn(),
  });
}

describe("JourneyGuardianView & recalculateJourneyAlerts", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("does not call recalculate-alerts when unauthenticated", () => {
    mockAuth(false);
    const spy = vi.spyOn(api, "recalculateJourneyAlerts");
    render(<JourneyGuardianView activeJourneyId="jrn_123" />);
    expect(screen.getByText(/Journey Guardian Alarms/i)).toBeDefined();
    expect(spy).not.toHaveBeenCalled();
  });

  it("does not call recalculate-alerts with a fake active_journey default when activeJourneyId is undefined", () => {
    mockAuth(true);
    const spy = vi.spyOn(api, "recalculateJourneyAlerts");
    render(<JourneyGuardianView />);
    expect(
      screen.getByText(/Select or create an active journey first to calculate destination reminder triggers/i)
    ).toBeDefined();
    expect(spy).not.toHaveBeenCalled();
  });

  it("surfaces 403/404 error state cleanly when recalculate-alerts fails", async () => {
    mockAuth(true);
    vi.spyOn(api, "recalculateJourneyAlerts").mockRejectedValueOnce(
      new Error("Access denied: you do not own this journey (403).")
    );
    render(<JourneyGuardianView activeJourneyId="jrn_forbidden" />);

    await waitFor(() => {
      const alert = screen.getByRole("alert");
      expect(alert.textContent).toContain("Access denied: you do not own this journey (403).");
    });
  });

  it("preserves 401, 403, and 404 detail messages in api.recalculateJourneyAlerts", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: false,
        status: 401,
        json: async () => ({ detail: "Authentication required" }),
      })
      .mockResolvedValueOnce({
        ok: false,
        status: 403,
        json: async () => ({ detail: "Access denied: you do not own this journey." }),
      })
      .mockResolvedValueOnce({
        ok: false,
        status: 404,
        json: async () => ({ detail: "Journey 'jrn_x' not found." }),
      });
    vi.stubGlobal("fetch", fetchMock);

    await expect(api.recalculateJourneyAlerts("jrn_x")).rejects.toThrow("Authentication required");
    await expect(api.recalculateJourneyAlerts("jrn_x")).rejects.toThrow(
      "Access denied: you do not own this journey."
    );
    await expect(api.recalculateJourneyAlerts("jrn_x")).rejects.toThrow("Journey 'jrn_x' not found.");
    vi.unstubAllGlobals();
  });
});
