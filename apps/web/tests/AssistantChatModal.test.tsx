import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import React from "react";
import { AssistantChatModal } from "../components/AssistantChatModal";

describe("AssistantChatModal Component", () => {
  it("does not render when isOpen is false", () => {
    const { container } = render(<AssistantChatModal isOpen={false} onClose={vi.fn()} />);
    expect(container.firstChild).toBeNull();
  });

  it("renders assistant header and initial message when isOpen is true", () => {
    render(<AssistantChatModal isOpen={true} onClose={vi.fn()} />);

    expect(screen.getAllByText(/RailGuard AI Assistant/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Grounded on Verified Railway Records/i)).toBeDefined();
    expect(screen.getByPlaceholderText(/Ask about delays, coach layout, stations/i)).toBeDefined();
  });

  it("calls onClose when close button is clicked", () => {
    const onClose = vi.fn();
    render(<AssistantChatModal isOpen={true} onClose={onClose} />);

    const closeBtn = screen.getByRole("button", { name: /close assistant/i });
    fireEvent.click(closeBtn);

    expect(onClose).toHaveBeenCalled();
  });

  it("sends message and renders response", async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        response: "Train 12951 is approaching Vadodara Junction on time.",
        tools_called: ["railway_telemetry_lookup"],
        intent: "STATUS_INQUIRY",
      }),
    } as any);

    render(<AssistantChatModal isOpen={true} onClose={vi.fn()} />);

    const input = screen.getByPlaceholderText(/Ask about delays, coach layout, stations/i);
    fireEvent.change(input, { target: { value: "Where is my train?" } });

    const sendBtn = screen.getByRole("button", { name: /send message/i });
    fireEvent.click(sendBtn);

    // Should display the user query
    expect(screen.getByText("Where is my train?")).toBeDefined();

    // Should display the grounded assistant response
    await waitFor(() => {
      expect(screen.getByText(/Train 12951 is approaching Vadodara Junction on time/i)).toBeDefined();
      expect(screen.getByText(/Source: Verified Railway Telemetry & Directory/i)).toBeDefined();
    });
  });
});
