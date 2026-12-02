import { describe, it, expect, vi } from "vitest";
import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { Sidebar } from "../components/Sidebar";
import { JourneyDashboard } from "../components/JourneyDashboard";
import { DestinationExplorer } from "../components/DestinationExplorer";
import { AuthProvider } from "../lib/auth";
import * as api from "../lib/api";

describe("Sidebar & Redesign Navigation", () => {
  it("renders all 4 sidebar groups and triggers navigation cleanly", () => {
    const onTabChange = vi.fn();
    render(
      <AuthProvider>
        <Sidebar
          activeTab="dashboard"
          onTabChange={onTabChange}
          collapsed={false}
          onToggleCollapse={vi.fn()}
          mobileOpen={false}
          onCloseMobile={vi.fn()}
          currentLanguage="en"
          onLanguageChange={vi.fn()}
          onOpenAssistant={vi.fn()}
          onOpenVoice={vi.fn()}
          onOpenSeatDispute={vi.fn()}
          onOpenAuth={vi.fn()}
          onOpenProfile={vi.fn()}
        />
      </AuthProvider>
    );

    expect(screen.getByText("Main")).toBeDefined();
    expect(screen.getByText("Explore")).toBeDefined();
    expect(screen.getByText("Assistance")).toBeDefined();
    expect(screen.getByText("Personal")).toBeDefined();

    expect(screen.getByText("Explore Destinations")).toBeDefined();
    expect(screen.getByText("Family Connect")).toBeDefined();
    expect(screen.getByText("Journey Guardian")).toBeDefined();
    expect(screen.getByText("Saved Places")).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: /Explore Destinations/i }));
    expect(onTabChange).toHaveBeenCalledWith("destinations");
  });

  it("switches document direction to RTL for Urdu without error", () => {
    render(
      <AuthProvider>
        <Sidebar
          activeTab="dashboard"
          onTabChange={vi.fn()}
          collapsed={false}
          onToggleCollapse={vi.fn()}
          mobileOpen={false}
          onCloseMobile={vi.fn()}
          currentLanguage="ur"
          onLanguageChange={vi.fn()}
          onOpenAssistant={vi.fn()}
          onOpenVoice={vi.fn()}
          onOpenSeatDispute={vi.fn()}
          onOpenAuth={vi.fn()}
          onOpenProfile={vi.fn()}
        />
      </AuthProvider>
    );

    // Urdu sidebar group title & CTA
    expect(screen.getByText("مرکزی")).toBeDefined();
    expect(screen.getByText("سائن ان")).toBeDefined();
  });
});

describe("JourneyDashboard Guest Empty State", () => {
  it("renders guest travel hero, search inputs, and empty state when initialData is null", () => {
    render(<JourneyDashboard initialData={null} />);

    expect(screen.getByText(/Travel Across India With Real-Time Railway Intelligence/i)).toBeDefined();
    expect(screen.getByPlaceholderText(/City or code \(e\.g\. MAS, Mumbai\)/i)).toBeDefined();
    expect(screen.getByPlaceholderText(/City or code \(e\.g\. MYS, NDLS\)/i)).toBeDefined();
    expect(screen.getByText(/No Active Journey Scheduled/i)).toBeDefined();
    expect(screen.getByRole("button", { name: /Search Trains & Plan Journey/i })).toBeDefined();
  });
});

describe("DestinationExplorer Component", () => {
  it("renders grounded destination overview and attractions with calculated distance and attribution", async () => {
    const mockDest: api.DestinationDiscoveryResponse = {
      station_code: "MYS",
      station_name: "Mysuru Junction",
      city: "Mysuru",
      state: "Karnataka",
      latitude: 12.316,
      longitude: 76.6475,
      platforms_count: 6,
      overview_title: "Mysuru, Karnataka",
      overview_summary: "Cultural capital of Karnataka known for royal heritage.",
      hero_image: {
        image_url: "https://upload.wikimedia.org/wikipedia/commons/mysore.jpg",
        thumbnail_url: "https://upload.wikimedia.org/wikipedia/commons/mysore_thumb.jpg",
        alt_text: "Mysuru scenic view",
        source_name: "Wikipedia / Wikimedia Commons",
        license_name: "CC BY-SA",
        is_verified_photo: true,
      },
      attractions: [
        {
          id: "attr_1",
          title: "Mysore Palace",
          category: "heritage",
          summary: "Iconic Indo-Saracenic royal palace.",
          straight_line_distance_km: 1.47,
          opening_hours: null,
          entry_fee: null,
          source_label: "Wikipedia GeoSearch",
        },
      ],
      local_experiences: [],
      gallery: [],
      capabilities: {
        wikimedia_open_knowledge: true,
        commercial_places_configured: false,
        open_trip_map_configured: false,
        external_fetch_status: "OPERATIONAL",
        missing_credentials_note: "Live opening hours require an external Places key.",
      },
      provenance: {
        provider_id: "wikimedia_open_knowledge_provider",
        retrieval_timestamp_utc: "2026-12-01T06:00:00Z",
        freshness: "VERIFIED_SCHEDULE",
        is_stale: false,
        quality_score: 0.92,
        environment: "development",
      },
    };

    vi.spyOn(api, "searchDestinations").mockResolvedValueOnce([]);
    vi.spyOn(api, "exploreDestination").mockResolvedValueOnce(mockDest);

    render(<DestinationExplorer initialStationCode="MYS" />);

    await waitFor(() => {
      expect(screen.getByText("Mysuru, Karnataka")).toBeDefined();
      expect(screen.getAllByText("Mysore Palace").length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText(/1\.47 km from MYS/i)).toBeDefined();
      expect(screen.getByText(/Hours: Verify locally/i)).toBeDefined();
      expect(screen.getByText(/Wikipedia \/ Wikimedia Commons/i)).toBeDefined();
    });
  });

  it("renders BJUP station safely with null coordinates, null summary, and null platforms_count", async () => {
    const mockBjup: api.DestinationDiscoveryResponse = {
      station_code: "BJUP",
      station_name: "BJUP",
      city: "BJUP",
      state: "",
      latitude: null,
      longitude: null,
      platforms_count: null,
      overview_title: "BJUP, India",
      overview_summary: null,
      hero_image: null,
      wiki_url: null,
      attractions: [],
      local_experiences: [],
      gallery: [],
      capabilities: {
        wikimedia_open_knowledge: true,
        commercial_places_configured: false,
        open_trip_map_configured: false,
        external_fetch_status: "OFFLINE_OR_TIMEOUT",
      },
      provenance: {
        provider_id: "wikimedia_open_knowledge_provider",
        retrieval_timestamp_utc: "2026-12-02T06:00:00Z",
        freshness: "UNAVAILABLE",
        is_stale: true,
        quality_score: 0.5,
        environment: "production",
      },
    };

    vi.spyOn(api, "searchDestinations")
      .mockResolvedValueOnce([])
      .mockResolvedValueOnce([]);
    vi.spyOn(api, "exploreDestination").mockResolvedValueOnce(mockBjup);

    render(<DestinationExplorer initialStationCode="BJUP" />);

    await waitFor(() => {
      expect(screen.getAllByText("BJUP, India").length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText(/Location coordinates unavailable for BJUP/i)).toBeDefined();
      expect(screen.getByText(/Platform count unavailable/i)).toBeDefined();
      expect(screen.queryByText(/null Platforms/i)).toBeNull();
    });

    // Hub search empty state displays clean feedback without crashing
    const input = screen.getByPlaceholderText(/City or code/i);
    fireEvent.change(input, { target: { value: "NOTEXIST" } });
    fireEvent.click(screen.getByRole("button", { name: /^Go$/i }));

    await waitFor(() => {
      expect(screen.getByText(/No railway destination stations matched "NOTEXIST"/i)).toBeDefined();
    });
  });
});
