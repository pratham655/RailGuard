import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import React from "react";
import { TrainDiscovery } from "../components/TrainDiscovery";
import * as api from "../lib/api";

describe("TrainDiscovery Component", () => {
  it("renders search input, search button and quick suggestions", () => {
    render(<TrainDiscovery />);
    expect(screen.getByPlaceholderText(/Enter train number or name/i)).toBeDefined();
    expect(screen.getByRole("button", { name: /search/i })).toBeDefined();
    expect(screen.getByText("12951")).toBeDefined();
    expect(screen.getByText("12004")).toBeDefined();
  });

  it("displays search results and DEMO/SANDBOX indicator", async () => {
    const mockTrain: api.Train = {
      train_number: "12951",
      train_name: "Mumbai Tejas Rajdhani Express",
      train_type: "Rajdhani",
      origin_station_code: "MMCT",
      destination_station_code: "NDLS",
      operating_days: ["MON", "TUE"],
      classes: ["1A", "2A"],
      total_distance_km: 1386.0,
      provenance: {
        provider_id: "sandbox_railway_adapter",
        retrieval_timestamp_utc: "2026-11-30T14:00:00Z",
        freshness: "SANDBOX",
        is_stale: false,
        quality_score: 1.0,
        environment: "sandbox",
      },
    };

    vi.spyOn(api, "searchTrains").mockResolvedValueOnce([mockTrain]);

    render(<TrainDiscovery />);
    const input = screen.getByPlaceholderText(/Enter train number or name/i);
    fireEvent.change(input, { target: { value: "12951" } });
    fireEvent.click(screen.getByRole("button", { name: /search/i }));

    await waitFor(() => {
      expect(screen.getByText(/Mumbai Tejas Rajdhani Express/i)).toBeDefined();
      expect(screen.getByText(/DEMO \/ SANDBOX/i)).toBeDefined();
    });
  });

  it("displays error message when search fails", async () => {
    vi.spyOn(api, "searchTrains").mockRejectedValueOnce(new Error("Network connection error"));

    render(<TrainDiscovery />);
    const input = screen.getByPlaceholderText(/Enter train number or name/i);
    fireEvent.change(input, { target: { value: "99999" } });
    fireEvent.click(screen.getByRole("button", { name: /search/i }));

    await waitFor(() => {
      expect(screen.getByText(/Network connection error/i)).toBeDefined();
    });
  });
});
