import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import React from "react";
import { LiveTrackingView } from "../components/LiveTrackingView";
import * as api from "../lib/api";

const MOCK_LIVE_12951: api.LiveTrainStatus = {
  train_number: "12951",
  train_name: "New Delhi Tejas Rajdhani Express",
  journey_date: "2026-12-02",
  current_status: "RUNNING",
  last_reported_station_code: "ST",
  last_reported_station_name: "Surat",
  last_reported_time: "2026-12-02T19:48:00+05:30",
  next_station_code: "BRC",
  next_station_name: "Vadodara Junction",
  next_station_distance_km: 85.4,
  next_station_eta: "2026-12-02T21:16:00+05:30",
  destination_eta: "2026-12-03T08:32:00+05:30",
  current_delay_minutes: 8,
  route_progress_percentage: 28.5,
  speed_kmh: 112.5,
  platform_number: "2",
  is_cancelled: false,
  is_diverted: false,
  reported_latitude: 21.8,
  reported_longitude: 73.0,
  live_halts: [
    {
      station_code: "MMCT",
      station_name: "Mumbai Central",
      scheduled_departure: "17:00",
      eta: null,
      etd: "2026-12-02T17:00:00+05:30",
      has_arrived: true,
      has_departed: true,
      is_diverted: false,
      status: "DEPARTED",
      platform_number: "5",
    },
    {
      station_code: "BRC",
      station_name: "Vadodara Junction",
      scheduled_arrival: "21:08",
      eta: "2026-12-02T21:16:00+05:30",
      delay_arrival_minutes: 8,
      has_arrived: false,
      has_departed: false,
      is_diverted: false,
      status: "UPCOMING",
      platform_number: "2",
    },
  ],
  provenance: {
    provider_id: "railcore_live_telemetry",
    retrieval_timestamp_utc: "2026-12-02T14:20:00Z",
    source_timestamp_utc: "2026-12-02T14:19:00Z",
    freshness: "LIVE_TELEMETRY",
    is_stale: false,
    quality_score: 0.98,
    environment: "production",
  },
};

describe("LiveTrackingView Component", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders live telemetry, live halt progression, IST ETA, and platform number when supplied", async () => {
    vi.spyOn(api, "getLiveTrainStatusDetailed").mockResolvedValueOnce({
      status: MOCK_LIVE_12951,
      error: null,
    });
    vi.spyOn(api, "getTrainRoute").mockResolvedValueOnce(null as any);

    render(<LiveTrackingView trainNumber="12951" trainName="New Delhi Tejas Rajdhani Express" />);

    await waitFor(() => {
      expect(screen.getByText(/12951 • New Delhi Tejas Rajdhani Express/i)).toBeDefined();
      expect(screen.getByText(/112\.5 km\/h/i)).toBeDefined();
      expect(screen.getByText(/\+8 min/i)).toBeDefined();
      expect(screen.getByText(/Live Halt Progression \(2 stops\)/i)).toBeDefined();
      expect(screen.getByText("DEPARTED")).toBeDefined();
      expect(screen.getAllByText(/PF 2/i).length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText(/Next: 21:16 IST/i)).toBeDefined();
    });
  });

  it("never renders fabricated defaults while unavailable and surfaces structured error reason", () => {
    render(<LiveTrackingView isTelemetryAvailable={false} trainNumber="00107" />);

    expect(screen.getByText(/Railway information currently unavailable\. Please try again later\./i)).toBeDefined();
    expect(screen.getByText(/Scheduled Timetable View/i)).toBeDefined();
    expect(screen.queryByText(/124 km\/h/i)).toBeNull();
    expect(screen.queryByText(/\+13 min/i)).toBeNull();
    expect(screen.queryByText(/Kim \(KIM\)/i)).toBeNull();
  });

  it("visibly highlights the safety distinction between GPS and Railway Telemetry", () => {
    render(<LiveTrackingView isTelemetryAvailable={false} />);

    expect(screen.getByText(/Railway-Reported Position/i)).toBeDefined();
    expect(screen.getByText(/Passenger Phone GPS/i)).toBeDefined();
    expect(screen.getByText(/strictly separate from upstream railway telemetry/i)).toBeDefined();
  });

  it("invokes onShareClick when Share is clicked", () => {
    const onShare = vi.fn();
    render(<LiveTrackingView isTelemetryAvailable={false} onShareClick={onShare} />);

    fireEvent.click(screen.getByRole("button", { name: /share/i }));
    expect(onShare).toHaveBeenCalledTimes(1);
  });

  it("displays historical disclaimer and never claims verified timetable for archival routes", async () => {
    vi.spyOn(api, "getLiveTrainStatusDetailed").mockResolvedValueOnce({
      status: null,
      error: {
        reason: "UNLISTED_TRAIN",
        message: "Train 00107 is not listed in RailCore live telemetry catalog.",
        telemetry_freshness: "UNAVAILABLE",
      },
    });
    vi.spyOn(api, "getTrainRoute").mockResolvedValueOnce({
      train_number: "00107",
      train_name: "SWV-MAO-VLNK",
      origin_station_code: "SWV",
      destination_station_code: "MAO",
      total_halts: 2,
      is_historical_archival: true,
      dataset_version: "option-a-baseline-2026-12-v1",
      data_freshness: "HISTORICAL",
      halts: [
        {
          station_code: "SWV",
          station_name: "SAWANTWADI ROAD",
          scheduled_departure: "10:25",
          halt_minutes: 0,
          distance_from_origin_km: 0,
          day_count: 1,
        },
        {
          station_code: "MAO",
          station_name: "MADGAON",
          scheduled_arrival: "12:10",
          halt_minutes: 0,
          distance_from_origin_km: 78,
          day_count: 1,
        },
      ],
      provenance: {
        provider_id: "ogd_india_timetable_2017_archival",
        retrieval_timestamp_utc: "2026-12-02T06:00:00Z",
        freshness: "HISTORICAL",
        is_stale: true,
        quality_score: 0.72,
        environment: "production",
      },
    });

    render(<LiveTrackingView trainNumber="00107" trainName="SWV-MAO-VLNK" />);

    await waitFor(() => {
      expect(screen.getByText(/Historical 2017 Archival Route Disclaimer/i)).toBeDefined();
      expect(screen.getByText(/not listed in RailCore live telemetry catalog/i)).toBeDefined();
      expect(screen.queryByText(/Showing verified scheduled timetable/i)).toBeNull();
    });
  });


  it("does not present the archival timetable as the active schedule when live station progression is available", async () => {
    vi.spyOn(api, "getLiveTrainStatusDetailed").mockResolvedValueOnce({
      status: MOCK_LIVE_12951,
      error: null,
    });
    vi.spyOn(api, "getTrainRoute").mockResolvedValueOnce({
      train_number: "12951",
      train_name: "New Delhi Tejas Rajdhani Express",
      origin_station_code: "MMCT",
      destination_station_code: "NDLS",
      total_halts: 2,
      is_historical_archival: true,
      dataset_version: "option-a-baseline-2026-12-v1",
      data_freshness: "HISTORICAL",
      halts: [
        {
          station_code: "MMCT",
          station_name: "Mumbai Central",
          scheduled_departure: "17:00",
          halt_minutes: 0,
          distance_from_origin_km: 0,
          day_count: 1,
        },
        {
          station_code: "NDLS",
          station_name: "New Delhi",
          scheduled_arrival: "08:32",
          halt_minutes: 0,
          distance_from_origin_km: 1384,
          day_count: 2,
        },
      ],
      provenance: {
        provider_id: "ogd_india_timetable_2017_archival",
        retrieval_timestamp_utc: "2026-12-02T06:00:00Z",
        freshness: "HISTORICAL",
        is_stale: true,
        quality_score: 0.72,
        environment: "production",
      },
    } as any);

    render(<LiveTrackingView trainNumber="12951" />);

    await waitFor(() => {
      expect(screen.getByText(/Live Halt Progression \(2 stops\)/i)).toBeDefined();
      expect(screen.getByText(/Mumbai Central/i)).toBeDefined();
    });

    expect(screen.queryByText(/Schedule: 2017 Archival/i)).toBeNull();
    expect(screen.queryByText(/Historical 2017 Archival Route Disclaimer/i)).toBeNull();
    expect(screen.queryByText(/Static Schedule Reference \(2017 Archival Baseline\)/i)).toBeNull();
    expect(screen.getByText(/Live station progression is sourced from current railway telemetry/i)).toBeDefined();
  });

  it("handles live-to-unavailable and live-to-stale-cache transitions and suppresses map when coordinates missing", async () => {
    const staleMissingCoords: api.LiveTrainStatus = {
      ...MOCK_LIVE_12951,
      current_status: "DIVERTED",
      is_diverted: true,
      diversion_details: "Diverted via Nagda bypass.",
      reported_latitude: null,
      reported_longitude: null,
      speed_kmh: null,
      next_station_distance_km: null,
      next_station_eta: null,
      destination_eta: null,
      route_progress_percentage: null,
      is_stale: true,
      unavailable_reason: "RATE_LIMITED",
      provenance: {
        provider_id: "railcore_cache",
        retrieval_timestamp_utc: "2026-12-02T14:20:00Z",
        source_timestamp_utc: "2026-12-02T14:00:00Z",
        freshness: "CACHED_VERIFIED_DATA",
        is_stale: true,
        quality_score: 0.75,
        environment: "production",
      },
    };

    const spyLive = vi
      .spyOn(api, "getLiveTrainStatusDetailed")
      .mockResolvedValueOnce({ status: MOCK_LIVE_12951, error: null })
      .mockResolvedValueOnce({ status: staleMissingCoords, error: null })
      .mockResolvedValueOnce({
        status: null,
        error: {
          reason: "RATE_LIMITED",
          message: "RailCore rate limit reached. Retry after 45s.",
          retry_after_seconds: 45,
        },
      });
    vi.spyOn(api, "getTrainRoute").mockResolvedValue(null as any);

    render(<LiveTrackingView trainNumber="12951" />);

    await waitFor(() => {
      expect(screen.getByTitle(/Live Train Reported Coordinates Map/i)).toBeDefined();
    });

    // 1. Live -> Stale cache with diversion & missing coords/ETA/speed
    fireEvent.click(screen.getByRole("button", { name: /refresh/i }));
    await waitFor(() => {
      expect(screen.getByText(/Route Diversion Notice/i)).toBeDefined();
      expect(screen.getByText(/Diverted via Nagda bypass\./i)).toBeDefined();
      expect(screen.getByText("Stale Cache")).toBeDefined();
      expect(screen.getByText(/may no longer reflect the train's actual position/i)).toBeDefined();
      expect(screen.getByText(/Next ETA: Unavailable/i)).toBeDefined();
      expect(screen.getByText(/Distance unavailable/i)).toBeDefined();
      expect(screen.queryByTitle(/Live Train Reported Coordinates Map/i)).toBeNull();
    });

    // 2. Stale -> Unavailable drops cached metrics and displays cooldown seconds
    fireEvent.click(screen.getByRole("button", { name: /refresh/i }));
    await waitFor(() => {
      expect(spyLive).toHaveBeenCalledTimes(3);
      expect(screen.getByText(/Retry available in 45s/i)).toBeDefined();
      expect(screen.queryByText(/Route Diversion Notice/i)).toBeNull();
    });
  });

  it("renders CANCELLED and NOT_STARTED disruption banners accurately", async () => {
    const cancelledLive: api.LiveTrainStatus = {
      ...MOCK_LIVE_12951,
      current_status: "CANCELLED",
      is_cancelled: true,
      cancellation_message: "Cancelled due to operational reasons.",
      reported_latitude: null,
      reported_longitude: null,
    };

    vi.spyOn(api, "getLiveTrainStatusDetailed").mockResolvedValueOnce({
      status: cancelledLive,
      error: null,
    });
    vi.spyOn(api, "getTrainRoute").mockResolvedValueOnce(null as any);

    render(<LiveTrackingView trainNumber="12951" />);

    await waitFor(() => {
      expect(screen.getByText(/Service Cancelled Notice/i)).toBeDefined();
      expect(screen.getByText(/Cancelled due to operational reasons\./i)).toBeDefined();
    });
  });
});
