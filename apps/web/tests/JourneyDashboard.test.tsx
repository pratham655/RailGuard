import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import React from "react";
import { JourneyDashboard } from "../components/JourneyDashboard";

describe("JourneyDashboard Component", () => {
  it("renders train number, train name and station codes", () => {
    render(<JourneyDashboard />);

    // Verify train number and name are displayed
    expect(screen.getByText("12951")).toBeDefined();
    expect(screen.getByText(/Tejas Rajdhani Express/i)).toBeDefined();

    // Verify origin and destination are displayed
    expect(screen.getAllByText(/Mumbai Central/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/New Delhi/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/\(MMCT\)/i)).toBeDefined();
    expect(screen.getByText(/\(NDLS\)/i)).toBeDefined();
  });

  it("prioritizes core journey information: Next Halt, Delay, Alarms and Guardian", () => {
    render(<JourneyDashboard />);

    // Next Halt
    expect(screen.getByText(/Vadodara Junction/i)).toBeDefined();

    // Running delay
    expect(screen.getByText(/\+13 min/i)).toBeDefined();

    // Alarms armed
    expect(screen.getByText(/Guardian Active/i)).toBeDefined();
    expect(screen.getByText(/Journey Guardian:/i)).toBeDefined();
  });
});
