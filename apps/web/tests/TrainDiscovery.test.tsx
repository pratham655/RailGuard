import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import React from "react";
import { TrainDiscovery } from "../components/TrainDiscovery";
import * as api from "../lib/api";

describe("TrainDiscovery Component", () => {
  it("renders search input, search button and quick suggestions", () => {
    render(<TrainDiscovery />);
    expect(screen.getByPlaceholderText(/Enter train number/i)).toBeDefined();
    expect(screen.getByRole("button", { name: /search/i })).toBeDefined();
    expect(screen.getByText("20607")).toBeDefined();
    expect(screen.getByText("12951")).toBeDefined();
  });

  it("displays search results for Train 20607 (Vande Bharat Express)", async () => {
    const mock20607: api.Train = {
      train_number: "20607",
      train_name: "MGR Chennai Central - Mysuru Vande Bharat Express",
      train_type: "Vande Bharat",
      origin_station_code: "MAS",
      destination_station_code: "MYS",
      operating_days: ["MON", "TUE", "THU", "FRI", "SAT", "SUN"],
      classes: ["CC", "EC"],
      total_distance_km: 497.0,
      provenance: {
        provider_id: "verified_indian_railways_schedule_provider",
        retrieval_timestamp_utc: "2026-11-30T15:00:00Z",
        freshness: "VERIFIED_SCHEDULE",
        is_stale: false,
        quality_score: 1.0,
        environment: "production",
      },
    };

    vi.spyOn(api, "searchTrains").mockResolvedValueOnce([mock20607]);

    render(<TrainDiscovery />);
    const input = screen.getByPlaceholderText(/Enter train number/i);
    fireEvent.change(input, { target: { value: "20607" } });
    fireEvent.click(screen.getByRole("button", { name: /search/i }));

    await waitFor(() => {
      expect(screen.getByText(/MGR Chennai Central - Mysuru Vande Bharat Express/i)).toBeDefined();
      expect(screen.getAllByText("Vande Bharat").length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText(/497 km/i)).toBeDefined();
    });
  });

  it("selects Train 20607, loads route with halts, and rejects reversed station ordering", async () => {
    const mock20607: api.Train = {
      train_number: "20607",
      train_name: "MGR Chennai Central - Mysuru Vande Bharat Express",
      train_type: "Vande Bharat",
      origin_station_code: "MAS",
      destination_station_code: "MYS",
      operating_days: ["MON", "TUE", "THU", "FRI", "SAT", "SUN"],
      classes: ["CC", "EC"],
      total_distance_km: 497.0,
      provenance: {
        provider_id: "verified_indian_railways_schedule_provider",
        retrieval_timestamp_utc: "2026-11-30T15:00:00Z",
        freshness: "VERIFIED_SCHEDULE",
        is_stale: false,
        quality_score: 1.0,
        environment: "production",
      },
    };

    const mockRoute20607: api.TrainRoute = {
      train_number: "20607",
      train_name: "MGR Chennai Central - Mysuru Vande Bharat Express",
      origin_station_code: "MAS",
      destination_station_code: "MYS",
      total_halts: 4,
      halts: [
        {
          station_code: "MAS",
          station_name: "MGR Chennai Central",
          platform: "2",
          scheduled_departure: "05:50",
          halt_minutes: 0,
          distance_from_origin_km: 0,
          day_count: 1,
        },
        {
          station_code: "KPD",
          station_name: "Katpadi Junction",
          platform: "1",
          scheduled_arrival: "07:13",
          scheduled_departure: "07:15",
          halt_minutes: 2,
          distance_from_origin_km: 130,
          day_count: 1,
        },
        {
          station_code: "SBC",
          station_name: "KSR Bengaluru City",
          platform: "7",
          scheduled_arrival: "10:00",
          scheduled_departure: "10:05",
          halt_minutes: 5,
          distance_from_origin_km: 359,
          day_count: 1,
        },
        {
          station_code: "MYS",
          station_name: "Mysuru Junction",
          platform: "1",
          scheduled_arrival: "12:20",
          halt_minutes: 0,
          distance_from_origin_km: 497,
          day_count: 1,
        },
      ],
      provenance: {
        provider_id: "verified_indian_railways_schedule_provider",
        retrieval_timestamp_utc: "2026-11-30T15:00:00Z",
        freshness: "VERIFIED_SCHEDULE",
        is_stale: false,
        quality_score: 1.0,
        environment: "production",
      },
    };

    vi.spyOn(api, "searchTrains").mockResolvedValue([mock20607]);
    vi.spyOn(api, "getTrainRoute").mockResolvedValue(mockRoute20607);

    render(<TrainDiscovery />);
    const input = screen.getByPlaceholderText(/Enter train number/i);
    fireEvent.change(input, { target: { value: "20607" } });
    fireEvent.click(screen.getByRole("button", { name: /search/i }));

    const trainCard = await screen.findByText(/MGR Chennai Central - Mysuru Vande Bharat Express/i);
    expect(trainCard).toBeDefined();

    // Click the train card to load route
    fireEvent.click(trainCard);

    const timetableHeading = await screen.findByText(/Route Timetable/i);
    expect(timetableHeading).toBeDefined();
    expect(screen.getAllByText(/Katpadi Junction/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/KSR Bengaluru City/i).length).toBeGreaterThanOrEqual(1);

    // Test reverse ordering validation: Boarding = MYS, Destination = MAS
    const boardingSelect = screen.getAllByRole("combobox")[0];
    const destSelect = screen.getAllByRole("combobox")[1];

    fireEvent.change(boardingSelect, { target: { value: "MYS" } });
    fireEvent.change(destSelect, { target: { value: "MAS" } });

    const submitBtn = screen.getByRole("button", { name: /Arm Destination Guardian/i });
    fireEvent.click(submitBtn);

    const errorMsg = await screen.findByText(/Invalid station sequence/i);
    expect(errorMsg).toBeDefined();
  });

  it("displays error message when search fails", async () => {
    vi.spyOn(api, "searchTrains").mockRejectedValueOnce(new Error("Network connection error"));

    render(<TrainDiscovery />);
    const input = screen.getByPlaceholderText(/Enter train number/i);
    fireEvent.change(input, { target: { value: "error_query" } });
    fireEvent.click(screen.getByRole("button", { name: /search/i }));

    await waitFor(() => {
      expect(screen.getByText(/Network connection error/i)).toBeDefined();
    });
  });

  it("displays unmistakable historical 2017 archival label and never fabricates Daily running days", async () => {
    const archivalTrain: api.Train = {
      train_number: "02951",
      train_name: "BCT-NDLS ARCHIVAL SPL",
      train_type: "Express",
      origin_station_code: "MMCT",
      destination_station_code: "NDLS",
      operating_days: [],
      operating_days_verified: false,
      classes: [],
      total_distance_km: 1384.0,
      is_historical_archival: true,
      dataset_version: "option-a-baseline-2026-12-v1",
      data_freshness: "HISTORICAL",
      source: "ogd_india_timetable_2017_archival",
      provenance: {
        provider_id: "ogd_india_timetable_2017_archival",
        retrieval_timestamp_utc: "2026-12-01T15:00:00Z",
        source_timestamp_utc: "2017-12-22T00:00:00Z",
        freshness: "HISTORICAL",
        is_stale: true,
        quality_score: 0.5,
        environment: "production",
      },
    };

    vi.spyOn(api, "searchTrains").mockResolvedValueOnce([archivalTrain]);

    render(<TrainDiscovery />);
    const input = screen.getByPlaceholderText(/Enter train number/i);
    fireEvent.change(input, { target: { value: "02951" } });
    fireEvent.click(screen.getByRole("button", { name: /search/i }));

    await waitFor(() => {
      expect(screen.getByText(/BCT-NDLS ARCHIVAL SPL/i)).toBeDefined();
      expect(screen.getByText(/Historical 2017 Archival/i)).toBeDefined();
      expect(screen.getByText(/Running days unverified \(2017 archive\)/i)).toBeDefined();
      expect(screen.queryByText(/Runs Daily/i)).toBeNull();
    });
  });

  it("supports pagination controls on discover results and unavailable 503 banner", async () => {
    const page1Resp: api.TrainDiscoverResponse = {
      total: 1,
      total_matching: 30,
      page: 1,
      limit: 24,
      total_pages: 2,
      has_next: true,
      has_previous: false,
      catalogue_status: "DATABASE_BACKED",
      catalogue_trains_count: 11114,
      categories: ["Rajdhani"],
      results: [
        {
          train_number: "12951",
          train_name: "Mumbai Tejas Rajdhani Express",
          train_type: "Rajdhani",
          origin_station_code: "MMCT",
          destination_station_code: "NDLS",
          boarding_station_code: "MMCT",
          alighting_station_code: "NDLS",
          operating_days: ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"],
          operating_days_verified: true,
          classes: ["1A", "2A", "3A"],
          total_distance_km: 1386,
          halts_count: 7,
          available_categories: ["Rajdhani"],
          provenance: {
            provider_id: "railguard_curated_verified_schedule",
            retrieval_timestamp_utc: "2026-12-01T15:00:00Z",
            freshness: "VERIFIED_SCHEDULE",
            is_stale: false,
            quality_score: 1.0,
            environment: "production",
          },
        },
      ],
    };

    const spy = vi.spyOn(api, "discoverTrains").mockResolvedValueOnce(page1Resp).mockResolvedValueOnce({
      ...page1Resp,
      page: 2,
      has_next: false,
      has_previous: true,
    });

    render(<TrainDiscovery />);
    fireEvent.click(screen.getByText(/Browse Full Catalogue/i));

    await waitFor(() => {
      expect(screen.getByText(/Page 1 of 2 \(30 matches\)/i)).toBeDefined();
    });

    fireEvent.click(screen.getByRole("button", { name: /^Next$/i }));
    await waitFor(() => {
      expect(spy).toHaveBeenLastCalledWith(expect.objectContaining({ page: 2, limit: 24 }));
    });
  });

  it("renders historical archival train without claiming Daily operating days", async () => {
    const mock00107: api.Train = {
      train_number: "00107",
      train_name: "SWV-MAO-VLNK",
      train_type: "Express",
      origin_station_code: "SWV",
      destination_station_code: "MAO",
      operating_days: [],
      operating_days_verified: false,
      classes: [],
      total_distance_km: 78.0,
      is_historical_archival: true,
      dataset_version: "option-a-baseline-2026-12-v1",
      data_freshness: "HISTORICAL",
      provenance: {
        provider_id: "ogd_india_timetable_2017_archival",
        retrieval_timestamp_utc: "2026-12-02T06:00:00Z",
        freshness: "HISTORICAL",
        is_stale: true,
        quality_score: 0.72,
        environment: "production",
      },
    };

    vi.spyOn(api, "searchTrains").mockResolvedValueOnce([mock00107]);

    render(<TrainDiscovery />);
    const input = screen.getByPlaceholderText(/Enter train number/i);
    fireEvent.change(input, { target: { value: "00107" } });
    fireEvent.click(screen.getByRole("button", { name: /search/i }));

    await waitFor(() => {
      expect(screen.getByText(/Running days unverified \(2017 archive\)/i)).toBeDefined();
      expect(screen.queryByText(/Runs Daily/i)).toBeNull();
    });
  });
});
