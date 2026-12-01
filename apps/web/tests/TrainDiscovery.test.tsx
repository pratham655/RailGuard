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
});
