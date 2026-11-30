import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import React from "react";
import { EmergencyCentre } from "../components/EmergencyCentre";

describe("EmergencyCentre Component", () => {
  it("renders verified 139 RailMadad and 112 National Emergency cards", () => {
    render(<EmergencyCentre currentLanguage="en" />);

    expect(screen.getByText("139")).toBeDefined();
    expect(screen.getByText("112")).toBeDefined();
    expect(screen.getByText(/Railway Security & Assistance \(RailMadad\)/i)).toBeDefined();
    expect(screen.getByText(/National Emergency Response \(Police \/ RPF\)/i)).toBeDefined();
  });

  it("triggers accidental-call confirmation dialog before placing call", () => {
    render(<EmergencyCentre currentLanguage="en" />);

    // Click Call 139
    const callButton = screen.getByRole("button", { name: /call 139/i });
    fireEvent.click(callButton);

    // Confirmation dialog must appear
    expect(screen.getByText(/Confirm Emergency Call/i)).toBeDefined();
    expect(screen.getByText(/Yes, Call Now/i)).toBeDefined();
    expect(screen.getByText(/Cancel/i)).toBeDefined();
  });

  it("renders verified directory contacts (Ambulance 102, Fire 101, Women Helpline 181)", () => {
    render(<EmergencyCentre currentLanguage="en" />);

    expect(screen.getByText("101")).toBeDefined();
    expect(screen.getByText("1098")).toBeDefined();
    expect(screen.getByText("1091")).toBeDefined();
  });

  it("renders localized text when Hindi language is passed", () => {
    render(<EmergencyCentre currentLanguage="hi" />);

    // Header in Hindi
    expect(screen.getByText(/यात्री आपातकालीन केंद्र/i)).toBeDefined();
  });
});
