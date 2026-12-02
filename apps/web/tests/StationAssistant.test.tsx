import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import React from "react";
import { StationAssistant } from "../components/StationAssistant";
import * as api from "../lib/api";

describe("StationAssistant Component", () => {
  it("renders BJUP null-metadata station cleanly without null text or fabricated facilities", async () => {
    const mockBjupFacilities: api.StationFacilitiesResponse = {
      station_code: "BJUP",
      station_name: "BJUP",
      city: null,
      state: null,
      latitude: null,
      longitude: null,
      platforms_count: null,
      coords_verified: false,
      is_historical_archival: true,
      facilities: [],
      facilities_verified: false,
      facilities_status: "UNAVAILABLE",
      wheelchair_accessible: null,
      medical_booth: null,
      cloak_room: null,
      food_plaza: null,
      escalators_available: null,
      lounge_available: null,
      accessibility: {
        wheelchair_ramps: null,
        tactile_paths: null,
        escalators_available: null,
        divyangjan_support: "Request assistance at the Station Master Office.",
      },
      amenities: [],
      coach_position_indicators: "Platform count for BJUP (BJUP) is unavailable in the directory.",
      provenance: {
        provider_id: "ogd_india_timetable_2017_archival",
        retrieval_timestamp_utc: "2026-12-02T06:00:00Z",
        freshness: "HISTORICAL",
        is_stale: true,
        quality_score: 0.72,
        environment: "production",
      },
    };

    const bjupSuggestion: api.Station = {
      code: "BJUP",
      name: "BJUP",
      city: null,
      state: null,
      latitude: null,
      longitude: null,
      platforms_count: null,
      coords_verified: false,
      is_historical_archival: true,
      facilities: [],
      provenance: mockBjupFacilities.provenance,
    };

    vi.spyOn(api, "getStationFacilities").mockResolvedValueOnce(mockBjupFacilities);
    vi.spyOn(api, "exploreDestination").mockRejectedValueOnce(new Error("offline"));
    vi.spyOn(api, "searchStations").mockResolvedValueOnce([bjupSuggestion]);

    render(<StationAssistant stationCode="BJUP" />);

    await waitFor(() => {
      expect(screen.getByText(/Platform count not available/i)).toBeDefined();
      expect(screen.getByText(/Station Amenity Records Unavailable/i)).toBeDefined();
      expect(screen.queryByText(/null Platforms/i)).toBeNull();
    });

    // Accessibility tab shows "Availability unknown" instead of treating empty list as verified
    fireEvent.click(screen.getByRole("button", { name: /^Accessibility$/i }));
    await waitFor(() => {
      expect(screen.getAllByText(/Availability unknown/i).length).toBeGreaterThanOrEqual(2);
    });

    // Platform guidance tab shows unavailable without "null Active Platform(s)"
    fireEvent.click(screen.getByRole("button", { name: /^Platform Guidance$/i }));
    await waitFor(() => {
      expect(screen.getByText(/BJUP \(BJUP\) — Platform count not available/i)).toBeDefined();
      expect(screen.queryByText(/null Active Platform/i)).toBeNull();
    });

    // Search suggestion omits empty parentheses when city is null
    const input = screen.getByPlaceholderText(/Search station by code or city/i);
    fireEvent.change(input, { target: { value: "BJUP" } });
    await waitFor(() => {
      expect(screen.queryByText(/\(\)/)).toBeNull();
    });
  });
});
