import { describe, it, expect } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import React from "react";
import { CoachExplorer } from "../components/CoachExplorer";

describe("CoachExplorer Component", () => {
  it("renders coach details, 3D rake sequence, and user assigned accommodation", () => {
    render(<CoachExplorer coachNumber="B4" myBerthNumber={34} />);

    expect(screen.getAllByText(/Coach B4 • LHB AC 3-Tier/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Exterior 3D Rake/i)).toBeDefined();
    expect(screen.getByText(/Interior 3D Coach/i)).toBeDefined();
    expect(screen.getByText(/Accessible 2D Map/i)).toBeDefined();

    // Rake sequence contains locomotive and coach B4
    expect(screen.getByText("WAP-7")).toBeDefined();
    expect(screen.getByText("★ Booked")).toBeDefined();
  });

  it("toggles between Exterior 3D, Interior 3D, and accessible 2D layout grid", () => {
    render(<CoachExplorer coachNumber="B4" myBerthNumber={34} />);

    // Initially Exterior 3D view is active
    expect(screen.getByText(/3D LHB Exterior Projection • Standard IR Livery/i)).toBeDefined();

    // Switch to Interior 3D
    const btnInterior = screen.getByRole("button", { name: /Interior 3D Coach/i });
    fireEvent.click(btnInterior);
    expect(screen.getByText(/Find My Berth 34/i)).toBeDefined();

    // Switch to 2D view
    const btn2D = screen.getByRole("button", { name: /Accessible 2D Map/i });
    fireEvent.click(btn2D);

    // 2D grid should be visible
    expect(screen.getByText(/Full Coach 72-Berth Layout Grid/i)).toBeDefined();
    expect(screen.getByText("34")).toBeDefined();
  });

  it("updates selected berth information when inspecting a berth in 2D mode", () => {
    render(<CoachExplorer coachNumber="B4" myBerthNumber={34} />);

    // Switch to 2D mode
    fireEvent.click(screen.getByRole("button", { name: /Accessible 2D Map/i }));

    // Click on Berth 1 (Lower berth in cabin 1)
    const berth1 = screen.getByRole("button", { name: /^1\s*LO/i });
    fireEvent.click(berth1);

    // Inspecting card updates
    expect(screen.getByText(/Inspecting Berth #1/i)).toBeDefined();
    expect(screen.getByText(/LOWER Berth • Cabin 1/i)).toBeDefined();
  });
});
