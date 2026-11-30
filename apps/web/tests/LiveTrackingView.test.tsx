import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import React from "react";
import { LiveTrackingView } from "../components/LiveTrackingView";

describe("LiveTrackingView Component", () => {
  it("renders live telemetry header and route checkpoints", () => {
    render(<LiveTrackingView trainNumber="12951" trainName="New Delhi Tejas Rajdhani Express" />);

    expect(screen.getByText(/12951 • New Delhi Tejas Rajdhani Express/i)).toBeDefined();
    expect(screen.getByText(/Real-Time Railway Telemetry Feeds/i)).toBeDefined();
    expect(screen.getByText(/124 km\/h/i)).toBeDefined();
    expect(screen.getByText(/\+13 min/i)).toBeDefined();

    // Key halts along the route
    expect(screen.getByText("Mumbai Central")).toBeDefined();
    expect(screen.getByText("Vadodara Junction")).toBeDefined();
    expect(screen.getByText("New Delhi")).toBeDefined();
  });

  it("visibly displays unavailable message when live telemetry feed is offline", () => {
    render(<LiveTrackingView isTelemetryAvailable={false} />);

    expect(screen.getByText(/Railway information currently unavailable\. Please try again later\./i)).toBeDefined();
    expect(screen.getByText(/Scheduled Timetable View/i)).toBeDefined();
  });

  it("visibly highlights the safety distinction between GPS and Railway Telemetry", () => {
    render(<LiveTrackingView />);

    expect(screen.getByText(/Railway-Reported Position/i)).toBeDefined();
    expect(screen.getByText(/Passenger Phone GPS/i)).toBeDefined();
    expect(screen.getByText(/High-accuracy local GNSS active/i)).toBeDefined();
  });

  it("invokes onShareClick when Share is clicked", () => {
    const onShare = vi.fn();
    render(<LiveTrackingView onShareClick={onShare} />);

    const shareBtn = screen.getByRole("button", { name: /share/i });
    fireEvent.click(shareBtn);

    expect(onShare).toHaveBeenCalledTimes(1);
  });
});
