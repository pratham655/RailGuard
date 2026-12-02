import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import React from "react";
import { PhotographicHero } from "../components/ui/PhotographicHero";
import { TravelInspirationStrip } from "../components/TravelInspirationStrip";
import { AssistantChatModal } from "../components/AssistantChatModal";

describe("Railway Photography & Text Assistant", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders PhotographicHero with verified Wikimedia railway attribution and clean fallback", async () => {
    const heroData = {
      section: "discovery",
      headline_tag: "Semi-High-Speed Rail",
      title: "Vande Bharat Express",
      caption: "Indigenous semi-high-speed trainset.",
      disclaimer: "Representative rolling-stock photograph via Wikimedia Commons.",
      retrieved_at_utc: "2026-12-01T00:00:00Z",
      media: {
        image_url: "https://upload.wikimedia.org/wikipedia/commons/vande_bharat.jpg",
        thumbnail_url: "https://upload.wikimedia.org/wikipedia/commons/thumb/vande_bharat.jpg",
        alt_text: "Vande Bharat Express train operated by Indian Railways",
        source_name: "Wikimedia Commons / Wikipedia",
        license_name: "CC BY-SA",
        attribution_text: "Photo via Wikimedia Commons • Vande Bharat Express",
        source_page_url: "https://en.wikipedia.org/wiki/Vande_Bharat_Express",
        is_verified_photo: true,
      },
    };

    render(
      <PhotographicHero
        section="discovery"
        initialHero={heroData}
        title="Explore Express Corridors"
        subtitle="Verified schedules across India."
      />
    );

    const img = screen.getByRole("img", { name: /Vande Bharat Express train operated by Indian Railways/i });
    expect(img.getAttribute("src")).toContain("wikimedia.org");
    expect(screen.getByText(/Photo via Wikimedia Commons/i)).toBeDefined();
    expect(screen.getByLabelText(/Inspect photo source and license/i)).toBeDefined();

    // Offline / unverified fallback renders zero broken <img> tags
    const offlineData = {
      ...heroData,
      media: { ...heroData.media, image_url: null, thumbnail_url: null, is_verified_photo: false },
    };
    const { container } = render(
      <PhotographicHero section="dashboard" initialHero={offlineData} title="Offline Hero" />
    );
    expect(container.querySelector("img")).toBeNull();
    expect(screen.getByText("Offline Hero")).toBeDefined();
  });

  it("renders TravelInspirationStrip cards when gallery endpoint responds", async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        total: 2,
        attribution_summary: "Wikimedia Commons licensed railway media",
        items: [
          {
            section: "discovery",
            headline_tag: "Semi-High-Speed Rail",
            title: "Vande Bharat Showcase",
            caption: "Modern chair-car express.",
            retrieved_at_utc: "2026-12-01T00:00:00Z",
            media: {
              image_url: "https://upload.wikimedia.org/vb.jpg",
              thumbnail_url: "https://upload.wikimedia.org/vb.jpg",
              alt_text: "Vande Bharat Express",
              source_name: "Wikimedia Commons",
              license_name: "CC BY-SA",
              attribution_text: "Wikimedia",
              source_page_url: "https://en.wikipedia.org/wiki/Vande_Bharat_Express",
              is_verified_photo: true,
            },
          },
        ],
      }),
    } as any);

    render(<TravelInspirationStrip />);

    await waitFor(() => {
      expect(screen.getByText("Railway Travel Inspiration")).toBeDefined();
      expect(screen.getByText("Vande Bharat Showcase")).toBeDefined();
    });
  });

  it("supports AssistantChatModal OpenRouter model provenance, error retry, and reset", async () => {
    let callCount = 0;
    global.fetch = vi.fn().mockImplementation(async () => {
      callCount += 1;
      if (callCount === 1) {
        return { ok: false, status: 503 } as any;
      }
      return {
        ok: true,
        json: async () => ({
          response: "Train 12951 scheduled departure is grounded.",
          model_used: "openai/gpt-4o-mini",
          provider_id: "openrouter",
          used_external_llm: true,
          tools_called: ["train_schedule_lookup"],
        }),
      } as any;
    });

    render(<AssistantChatModal isOpen={true} onClose={vi.fn()} />);

    const input = screen.getByPlaceholderText(/Ask about delays, coach layout, stations/i);
    fireEvent.change(input, { target: { value: "Check 12951 schedule" } });
    fireEvent.click(screen.getByRole("button", { name: /send message/i }));

    await waitFor(() => {
      expect(screen.getByText(/Retry Request/i)).toBeDefined();
    });

    fireEvent.click(screen.getByText(/Retry Request/i));

    await waitFor(() => {
      expect(screen.getByText(/Train 12951 scheduled departure is grounded/i)).toBeDefined();
      expect(screen.getByText(/OpenRouter \(openai\/gpt-4o-mini\)/i)).toBeDefined();
    });

    fireEvent.click(screen.getByRole("button", { name: /reset conversation/i }));
    expect(screen.queryByText(/Train 12951 scheduled departure is grounded/i)).toBeNull();
  });

  it("sends conversation_history across turns in AssistantChatModal and differentiates schedule vs greeting provenance", async () => {
    const capturedBodies: any[] = [];
    global.fetch = vi.fn().mockImplementation(async (_url: string, init: any) => {
      const body = JSON.parse(init.body);
      capturedBodies.push(body);
      if (body.message === "Hi") {
        return {
          ok: true,
          json: async () => ({
            response: "Hello! Ask me about any train.",
            tools_called: [],
            used_external_llm: false,
            model_used: "railguard_verified_grounding_engine",
          }),
        } as any;
      }
      return {
        ok: true,
        json: async () => ({
          response: "Verified schedule for Train 12951. Live telemetry is currently unavailable.",
          tools_called: ["get_verified_schedule_catalogue"],
          used_external_llm: false,
          model_used: "railguard_verified_grounding_engine",
        }),
      } as any;
    });

    render(<AssistantChatModal isOpen={true} onClose={vi.fn()} />);

    const input = screen.getByPlaceholderText(/Ask about delays, coach layout, stations/i);
    fireEvent.change(input, { target: { value: "Hi" } });
    fireEvent.click(screen.getByRole("button", { name: /send message/i }));

    await waitFor(() => {
      expect(screen.getByText(/Hello! Ask me about any train/i)).toBeDefined();
    });
    // Greeting should NOT render Verified Railway Telemetry badge
    expect(screen.queryByText(/Source: Verified Railway Telemetry/i)).toBeNull();

    // Second turn must send conversation_history including first turn
    fireEvent.change(input, { target: { value: "Is train 12951 delayed?" } });
    fireEvent.click(screen.getByRole("button", { name: /send message/i }));

    await waitFor(() => {
      expect(screen.getByText(/Source: Railway Schedule Directory/i)).toBeDefined();
    });

    expect(capturedBodies.length).toBeGreaterThanOrEqual(2);
    const secondPayload = capturedBodies[capturedBodies.length - 1];
    expect(Array.isArray(secondPayload.conversation_history)).toBe(true);
    expect(secondPayload.conversation_history.some((m: any) => m.content === "Hi")).toBe(true);
  });

});
