import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import React from "react";
import { JourneyDashboard, JourneyData } from "../components/JourneyDashboard";
import * as api from "../lib/api";

const SAMPLE_JOURNEY: JourneyData = {
  journeyId: "jrn_test_12951",
  trainNumber: "12951",
  trainName: "New Delhi Tejas Rajdhani Express",
  trainType: "Rajdhani",
  originStation: { code: "MMCT", name: "Mumbai Central", scheduledTime: "17:00" },
  destinationStation: { code: "NDLS", name: "New Delhi", scheduledTime: "08:32" },
  nextStation: { code: "BRC", name: "Vadodara Junction", eta: "21:16", distanceKm: 42 },
  currentDelayMinutes: 13,
  destinationEta: "08:32",
  journeyDate: "2026-12-02",
  countdown: { hours: 14, minutes: 45 },
  alarmsArmed: true,
  activeAlarmStage: "45m & 10m Station Wake-up Armed",
  familyShareActive: true,
  familyShareExpiry: "Expires in 18h",
  coach: "B4",
  berth: "34 (Side Lower)",
  dataFreshness: "LIVE_TELEMETRY",
  scheduleFreshness: "VERIFIED_SCHEDULE",
  providerSource: "railcore_live_telemetry",
};

describe("JourneyDashboard Component", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders train number, train name and station codes", () => {
    render(<JourneyDashboard initialData={SAMPLE_JOURNEY} />);

    expect(screen.getByText("12951")).toBeDefined();
    expect(screen.getByText(/Tejas Rajdhani Express/i)).toBeDefined();
    expect(screen.getAllByText(/Mumbai Central/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/New Delhi/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/\(MMCT\)/i)).toBeDefined();
    expect(screen.getByText(/\(NDLS\)/i)).toBeDefined();
  });

  it("prioritizes core journey information: Next Halt, Delay, Alarms and Guardian", () => {
    render(<JourneyDashboard initialData={SAMPLE_JOURNEY} />);

    expect(screen.getByText(/Vadodara Junction/i)).toBeDefined();
    expect(screen.getByText(/\+13 min/i)).toBeDefined();
    expect(screen.getByText(/Guardian Active/i)).toBeDefined();
    expect(screen.getByText(/Journey Guardian:/i)).toBeDefined();
  });

  it("marks telemetry UNAVAILABLE without overwriting schedule provenance when refresh fails", async () => {
    vi.spyOn(api, "getLiveTrainStatusDetailed").mockResolvedValueOnce({
      status: null,
      error: { reason: "TIMEOUT", message: "Upstream timed out." },
    });

    const histJourney: JourneyData = {
      ...SAMPLE_JOURNEY,
      trainNumber: "00107",
      scheduleFreshness: "HISTORICAL",
      dataFreshness: "CACHED_VERIFIED_DATA",
      currentDelayMinutes: 5,
    };
    render(<JourneyDashboard initialData={histJourney} />);

    fireEvent.click(screen.getByRole("button", { name: /refresh/i }));

    await waitFor(() => {
      expect(screen.getByText(/Telemetry Unavailable/i)).toBeDefined();
      expect(screen.getByText(/Schedule: 2017 Archival/i)).toBeDefined();
      expect(screen.queryByText(/On Time/i)).toBeNull();
    });
  });
});
