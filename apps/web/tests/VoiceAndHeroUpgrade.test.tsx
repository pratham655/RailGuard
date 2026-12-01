import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import React from "react";
import { PhotographicHero } from "../components/ui/PhotographicHero";
import { TravelInspirationStrip } from "../components/TravelInspirationStrip";
import { AssistantChatModal } from "../components/AssistantChatModal";
import { VoiceAssistantModal } from "../components/VoiceAssistantModal";
import { synthesizeVoiceSpeech } from "../lib/api";

describe("Railway Photography, OpenRouter Assistant & Voice Upgrade", () => {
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

  it("handles VoiceAssistantModal AI voice disclosure, mic unavailability guidance, and typed fallback", async () => {
    global.fetch = vi.fn().mockImplementation(async (url: string) => {
      if (String(url).includes("/voice/providers")) {
        return {
          ok: true,
          json: async () => ({
            active_voice_provider: "openrouter",
            openrouter_configured: true,
            openrouter_base_url: "https://openrouter.ai/api/v1",
            stt_model: "openai/whisper-large-v3",
            tts_model: "openai/gpt-4o-mini-tts",
            tts_voice: "alloy",
            valid_tts_voices: ["alloy", "nova"],
            live_catalog_checked: false,
            discovered_stt_models: [],
            discovered_tts_models: [],
            gemini_live_configured: false,
            ai_voice_disclosure: "Spoken responses are AI-generated.",
            language_support: [
              { code: "hi", name: "Hindi", stt_supported: true, tts_support_level: "full", note: "High accuracy Hindi STT/TTS." },
            ],
          }),
        } as any;
      }
      if (String(url).includes("/voice/interpret")) {
        return {
          ok: true,
          json: async () => ({
            detected_intent: "EMERGENCY_DISPATCH",
            is_deterministic_safety_intent: true,
            spoken_response: "Dial 112 for Police or 139 for RailMadad.",
            display_title: "Emergency Assistance Requested",
            display_message: "Confirm before dialing.",
            action: {
              action_type: "CALL_CONFIRMATION",
              target: "tel:112",
              requires_user_confirmation: true,
              confirmation_prompt: "Confirm immediate call to 112?",
            },
          }),
        } as any;
      }
      return { ok: false, status: 503, json: async () => ({ detail: "Audio unavailable offline" }) } as any;
    });

    // Stub MediaRecorder in jsdom so getUserMedia permission rejection path executes cleanly
    (globalThis as any).MediaRecorder = class {
      static isTypeSupported() {
        return true;
      }
    };
    Object.defineProperty(global.navigator, "mediaDevices", {
      value: {
        getUserMedia: vi.fn().mockRejectedValue(Object.assign(new Error("Denied"), { name: "NotAllowedError" })),
      },
      configurable: true,
    });

    render(<VoiceAssistantModal isOpen={true} onClose={vi.fn()} currentLanguage="hi" />);

    await waitFor(() => {
      expect(screen.getByText("AI-Generated Voice")).toBeDefined();
      expect(screen.getByText(/High accuracy Hindi STT\/TTS/i)).toBeDefined();
    });

    fireEvent.click(screen.getByRole("button", { name: /Start Voice Recording/i }));
    await waitFor(() => {
      expect(screen.getByText(/Microphone permission was denied/i)).toBeDefined();
    });

    // Use typed fallback for emergency voice route
    const typedBox = screen.getByLabelText(/Typed voice fallback input/i);
    fireEvent.change(typedBox, { target: { value: "I need emergency police help" } });
    fireEvent.click(screen.getByRole("button", { name: /Submit voice text query/i }));

    await waitFor(() => {
      expect(screen.getByText(/Emergency Assistance Requested/i)).toBeDefined();
      expect(screen.getByText(/Confirm immediate call to 112/i)).toBeDefined();
    });
  });

  it("sends wav response_format by default in synthesizeVoiceSpeech and reads audio headers", async () => {
    const fetchSpy = vi.fn().mockResolvedValue({
      ok: true,
      blob: async () => new Blob(["RIFF"], { type: "audio/wav" }),
      headers: new Headers({
        "X-Voice-Provider": "openrouter_tts",
        "X-Voice-Model": "google/gemini-3.8-flash-lite-tts",
        "X-Voice-Name": "Zephyr",
        "X-Audio-Format": "wav",
        "X-AI-Voice-Disclosure": "AI-generated voice response",
        "X-Language-Support-Note": "Full OpenRouter Whisper STT and TTS support.",
      }),
    } as any);
    global.fetch = fetchSpy;

    const result = await synthesizeVoiceSpeech("Train 12951 arriving soon", "en");

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const reqInit = fetchSpy.mock.calls[0][1];
    expect(JSON.parse(reqInit.body)).toEqual({
      text: "Train 12951 arriving soon",
      language_code: "en",
      response_format: "wav",
    });
    expect(result.model).toBe("google/gemini-3.8-flash-lite-tts");
    expect(result.voiceName).toBe("Zephyr");
    expect(result.audioFormat).toBe("wav");
    expect(result.aiVoiceDisclosure).toBe("AI-generated voice response");
  });

  it("displays configured Chirp 3 model and surfaces 402 billing message without leaking secrets or retrying", async () => {
    let transcribeCalls = 0;
    global.fetch = vi.fn().mockImplementation(async (url: string) => {
      if (String(url).includes("/voice/providers")) {
        return {
          ok: true,
          json: async () => ({
            active_voice_provider: "openrouter",
            openrouter_configured: true,
            openrouter_base_url: "https://openrouter.ai/api/v1",
            stt_model: "google/chirp-3",
            tts_model: "google/gemini-3.8-flash-lite-tts",
            tts_voice: "Zephyr",
            valid_tts_voices: ["Zephyr", "Puck"],
            live_catalog_checked: false,
            discovered_stt_models: [],
            discovered_tts_models: [],
            gemini_live_configured: false,
            ai_voice_disclosure: "AI-generated voice",
            language_support: [
              { code: "en", name: "English", stt_supported: true, tts_support_level: "full", note: "Google Chirp 3 STT (google/chirp-3) and Gemini Flash Lite TTS active." },
            ],
          }),
        } as any;
      }
      if (String(url).includes("/voice/transcribe")) {
        transcribeCalls += 1;
        return {
          ok: false,
          status: 402,
          headers: new Headers(),
          json: async () => ({ detail: "OpenRouter account lacks required audio credits (source=openrouter_credits)." }),
        } as any;
      }
      return { ok: false, status: 503, headers: new Headers(), json: async () => ({}) } as any;
    });

    (globalThis as any).MediaRecorder = class {
      state = "inactive";
      ondataavailable: any = null;
      onstop: any = null;
      mimeType = "audio/webm";
      static isTypeSupported() {
        return true;
      }
      start() {
        this.state = "recording";
      }
      stop() {
        this.state = "inactive";
        this.ondataavailable?.({ data: new Blob(["audio"], { type: "audio/webm" }) });
        this.onstop?.();
      }
    };
    Object.defineProperty(global.navigator, "mediaDevices", {
      value: {
        getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => [{ stop: vi.fn() }] }),
      },
      configurable: true,
    });

    render(<VoiceAssistantModal isOpen={true} onClose={vi.fn()} currentLanguage="en" />);

    await waitFor(() => {
      expect(screen.getByText(/OpenRouter • google\/chirp-3 \(EN\)/i)).toBeDefined();
      expect(screen.getByText(/Google Chirp 3 STT/i)).toBeDefined();
    });

    fireEvent.click(screen.getByRole("button", { name: /Start Voice Recording/i }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Stop and Send Recording/i })).toBeDefined();
    });

    // Test mic cancellation works cleanly
    fireEvent.click(screen.getByRole("button", { name: /Cancel Recording/i }));
    expect(screen.getByText(/Recording cancelled/i)).toBeDefined();
    expect(transcribeCalls).toBe(0);

    // Record and send -> verify single call (no auto-retry on 402) and clear 402 error message
    fireEvent.click(screen.getByRole("button", { name: /Start Voice Recording/i }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Stop and Send Recording/i })).toBeDefined();
    });
    fireEvent.click(screen.getByRole("button", { name: /Stop and Send Recording/i }));

    await waitFor(() => {
      expect(screen.getByText(/OpenRouter voice billing\/credit limit/i)).toBeDefined();
    });
    expect(transcribeCalls).toBe(1);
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
      expect(screen.getByText(/Source: Verified Schedule Directory/i)).toBeDefined();
    });

    expect(capturedBodies.length).toBeGreaterThanOrEqual(2);
    const secondPayload = capturedBodies[capturedBodies.length - 1];
    expect(Array.isArray(secondPayload.conversation_history)).toBe(true);
    expect(secondPayload.conversation_history.some((m: any) => m.content === "Hi")).toBe(true);
  });

  it("displays Local Ollama model badge in AssistantChatModal and Local faster-whisper in VoiceAssistantModal", async () => {
    global.fetch = vi.fn().mockImplementation(async (url: string) => {
      if (String(url).includes("/voice/providers")) {
        return {
          ok: true,
          json: async () => ({
            active_voice_provider: "piper",
            active_stt_provider: "faster_whisper",
            active_tts_provider: "piper",
            stt_ready: true,
            tts_ready: true,
            openrouter_configured: false,
            openrouter_base_url: "https://openrouter.ai/api/v1",
            stt_model: "small",
            tts_model: "en_US-lessac-medium",
            tts_voice: "en_US-lessac-medium",
            valid_tts_voices: ["en_US-lessac-medium", "hi_IN-rohan-medium"],
            live_catalog_checked: false,
            discovered_stt_models: [],
            discovered_tts_models: [],
            gemini_live_configured: false,
            ai_voice_disclosure: "Local AI voice.",
            language_support: [
              { code: "hi", name: "Hindi", stt_supported: true, tts_support_level: "full", note: "Local faster-whisper (small) STT; local Piper TTS (hi_IN-rohan-medium)." },
            ],
          }),
        } as any;
      }
      return {
        ok: true,
        json: async () => ({
          response: "Hello! Local Ollama qwen2.5:3b ready.",
          provider_id: "ollama",
          model_used: "qwen2.5:3b",
          used_external_llm: false,
          used_local_llm: true,
          tools_called: [],
        }),
      } as any;
    });

    render(<VoiceAssistantModal isOpen={true} onClose={vi.fn()} currentLanguage="hi" />);
    await waitFor(() => {
      expect(screen.getByText(/Local faster-whisper • small \(HI\)/i)).toBeDefined();
      expect(screen.getByText(/hi_IN-rohan-medium/i)).toBeDefined();
    });

    render(<AssistantChatModal isOpen={true} onClose={vi.fn()} />);
    const input = screen.getByPlaceholderText(/Ask about delays, coach layout, stations/i);
    fireEvent.change(input, { target: { value: "Hi" } });
    fireEvent.click(screen.getByRole("button", { name: /send message/i }));

    await waitFor(() => {
      expect(screen.getByText(/Local Ollama \(qwen2\.5:3b\)/i)).toBeDefined();
    });
  });
});
