/**
 * RailGuard Web API Client
 * Connects cleanly to FastAPI backend endpoints using typed models and provenance tracking.
 */

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface DataProvenance {
  provider_id: string;
  retrieval_timestamp_utc: string;
  source_timestamp_utc?: string;
  freshness:
    | "VERIFIED_SCHEDULE"
    | "LIVE_TELEMETRY"
    | "CACHED_VERIFIED_DATA"
    | "PHONE_GPS"
    | "AI_ESTIMATE"
    | "SANDBOX_MOCK"
    | "SANDBOX"
    | "UNAVAILABLE"
    | "REALTIME"
    | "FRESH"
    | "STALE"
    | "HISTORICAL"
    | "UNKNOWN";
  is_stale: boolean;
  quality_score: number;
  environment: "production" | "staging" | "sandbox" | "development";
}

export interface Train {
  train_number: string;
  train_name: string;
  train_type: string;
  origin_station_code: string;
  destination_station_code: string;
  operating_days: string[];
  classes: string[];
  total_distance_km: number;
  provenance: DataProvenance;
}

export interface TrainDiscoverItem extends Train {
  departure_time?: string;
  arrival_time?: string;
  duration_minutes?: number;
  duration_label?: string;
  boarding_station_code: string;
  boarding_station_name?: string;
  alighting_station_code: string;
  alighting_station_name?: string;
  segment_distance_km?: number;
  halts_count: number;
  available_categories: string[];
}

export interface TrainDiscoverResponse {
  total: number;
  categories: string[];
  results: TrainDiscoverItem[];
}

export interface StationHalt {
  station_code: string;
  station_name: string;
  platform?: string;
  scheduled_arrival?: string;
  scheduled_departure?: string;
  halt_minutes: number;
  distance_from_origin_km: number;
  day_count: number;
}

export interface TrainRoute {
  train_number: string;
  train_name: string;
  origin_station_code: string;
  destination_station_code: string;
  halts: StationHalt[];
  total_halts: number;
  provenance: DataProvenance;
}

export interface Station {
  code: string;
  name: string;
  city: string;
  state: string;
  latitude: number;
  longitude: number;
  platforms_count: number;
  facilities: string[];
  provenance: DataProvenance;
}

export interface StationAmenityDetail {
  name: string;
  location: string;
  operating_hours: string;
}

export interface StationFacilitiesResponse {
  station_code: string;
  station_name: string;
  city?: string;
  state?: string;
  latitude?: number;
  longitude?: number;
  platforms_count: number;
  facilities: string[];
  wheelchair_accessible: boolean;
  medical_booth: boolean;
  cloak_room: boolean;
  food_plaza: boolean;
  escalators_available: boolean;
  lounge_available?: boolean;
  accessibility?: {
    wheelchair_ramps: boolean;
    tactile_paths: boolean;
    escalators_available: boolean;
    divyangjan_support?: string;
  };
  amenities?: StationAmenityDetail[];
  coach_position_indicators: string;
  coach_positioning_guide?: string;
  provenance: DataProvenance;
}

export interface JourneyCreatePayload {
  train_number: string;
  boarding_station_code: string;
  destination_station_code: string;
  journey_date: string;
  coach?: string;
  berth?: string;
  pnr?: string;
}

export interface JourneyResponse {
  journey_id: string;
  user_id: string;
  train_number: string;
  train_name: string;
  boarding_station: StationHalt;
  destination_station: StationHalt;
  journey_date: string;
  scheduled_arrival_utc: string;
  estimated_arrival_utc: string;
  current_delay_minutes: number;
  is_active: boolean;
  coach?: string;
  berth?: string;
  pnr?: string;
  provenance: DataProvenance;
}

export interface LiveTrainStatus {
  train_number: string;
  train_name: string;
  journey_date: string;
  current_status: string;
  last_reported_station_code: string;
  last_reported_station_name: string;
  last_reported_time: string;
  next_station_code: string;
  next_station_name: string;
  next_station_distance_km: number;
  next_station_eta: string;
  destination_eta: string;
  current_delay_minutes: number;
  route_progress_percentage: number;
  speed_kmh: number;
  is_cancelled: boolean;
  is_diverted: boolean;
  reported_latitude?: number;
  reported_longitude?: number;
  provenance: DataProvenance;
}

export interface EmergencyContact {
  id: string;
  name: string;
  phone_number: string;
  category: string;
  is_national: boolean;
  is_toll_free: boolean;
  description: string;
}

export interface FamilyShareResponse {
  share_token: string;
  journey_id: string;
  user_id: string;
  train_number: string;
  train_name: string;
  boarding_station: string;
  destination_station: string;
  current_status: string;
  current_delay_minutes: number;
  destination_eta: string;
  created_at_utc: string;
  expires_at_utc: string;
  is_revoked: boolean;
  recipient_label?: string;
  shareable_url: string;
}

export interface PublicFamilyTrackingView {
  share_token: string;
  train_number: string;
  train_name: string;
  boarding_station: string;
  destination_station: string;
  current_station: string;
  destination_eta: string;
  current_delay_minutes: number;
  last_reported_time_utc: string;
  expires_at_utc: string;
  is_active: boolean;
  data_freshness: string;
  privacy_notice: string;
}

export interface MediaAttribution {
  image_url?: string | null;
  thumbnail_url?: string | null;
  alt_text: string;
  source_name: string;
  license_name?: string | null;
  attribution_text?: string | null;
  source_page_url?: string | null;
  is_verified_photo: boolean;
}

export interface AttractionItem {
  id: string;
  title: string;
  category: string;
  summary?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  straight_line_distance_km?: number | null;
  estimated_travel_note?: string | null;
  opening_hours?: string | null;
  entry_fee?: string | null;
  official_url?: string | null;
  accessibility_info?: string | null;
  image?: MediaAttribution | null;
  source_label: string;
}

export interface LocalExperienceItem {
  id: string;
  title: string;
  experience_type: string;
  description: string;
  source_label: string;
  official_url?: string | null;
  image?: MediaAttribution | null;
}

export interface DestinationDiscoveryResponse {
  station_code: string;
  station_name: string;
  city: string;
  state: string;
  latitude: number;
  longitude: number;
  platforms_count: number;
  overview_title: string;
  overview_summary?: string | null;
  hero_image?: MediaAttribution | null;
  wiki_url?: string | null;
  attractions: AttractionItem[];
  local_experiences: LocalExperienceItem[];
  gallery: MediaAttribution[];
  capabilities: {
    wikimedia_open_knowledge: boolean;
    commercial_places_configured: boolean;
    open_trip_map_configured: boolean;
    external_fetch_status: string;
    missing_credentials_note?: string | null;
  };
  provenance: DataProvenance;
}

export interface TrainCategoryMediaResponse {
  train_type: string;
  title: string;
  description?: string | null;
  media: MediaAttribution;
  provenance: DataProvenance;
}

export interface CoachLayout {
  coach_code: string;
  coach_type: string;
  display_title: string;
  total_berths: number;
  berths: {
    berth_number: number;
    berth_type: string;
    cabin_number: number;
    has_window: boolean;
    has_charging_port: boolean;
  }[];
  facilities: {
    facility_type: string;
    location_description: string;
  }[];
  has_3d_asset: boolean;
  model_asset_url: string;
  is_approximate: boolean;
}

export interface DynamicAlertReschedule {
  journey_id: string;
  train_number: string;
  original_eta_utc: string;
  recalculated_eta_utc: string;
  delay_offset_minutes: number;
  alert_triggers_epoch_millis: Record<string, number>;
  reschedule_reason: string;
}

// ---------------------------------------------------------------------------
// Auth Header Helper (Uses stored Bearer credential; never spoofs anonymous IDs)
// ---------------------------------------------------------------------------

function getAuthHeaders(includeContentType = true): Record<string, string> {
  const headers: Record<string, string> = {};
  if (includeContentType) {
    headers["Content-Type"] = "application/json";
  }
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("railguard_token");
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
  }
  return headers;
}

// ---------------------------------------------------------------------------
// API Methods
// ---------------------------------------------------------------------------

export async function searchTrains(query: string): Promise<Train[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/trains/search?q=${encodeURIComponent(query)}`);
  if (!res.ok) {
    throw new Error(`Train search failed: ${res.statusText}`);
  }
  const data = await res.json();
  return data.results || [];
}

export async function discoverTrains(filters: {
  q?: string;
  from_station?: string;
  to_station?: string;
  category?: string;
  departure_window?: string;
  max_duration_minutes?: number;
}): Promise<TrainDiscoverResponse> {
  const params = new URLSearchParams();
  if (filters.q) params.set("q", filters.q);
  if (filters.from_station) params.set("from_station", filters.from_station);
  if (filters.to_station) params.set("to_station", filters.to_station);
  if (filters.category && filters.category !== "All") params.set("category", filters.category);
  if (filters.departure_window && filters.departure_window !== "all") params.set("departure_window", filters.departure_window);
  if (filters.max_duration_minutes) params.set("max_duration_minutes", String(filters.max_duration_minutes));

  const res = await fetch(`${API_BASE_URL}/api/v1/trains/discover?${params.toString()}`);
  if (!res.ok) {
    throw new Error(`Failed to discover trains (${res.status})`);
  }
  return res.json();
}

export async function getTrainDetails(trainNumber: string): Promise<Train> {
  const res = await fetch(`${API_BASE_URL}/api/v1/trains/${encodeURIComponent(trainNumber)}`);
  if (!res.ok) {
    throw new Error(`Train ${trainNumber} not found: ${res.statusText}`);
  }
  return res.json();
}

export async function getTrainRoute(trainNumber: string): Promise<TrainRoute> {
  const res = await fetch(`${API_BASE_URL}/api/v1/trains/${encodeURIComponent(trainNumber)}/route`);
  if (!res.ok) {
    throw new Error(`Failed to load route for train ${trainNumber}: ${res.statusText}`);
  }
  return res.json();
}

export async function searchStations(query: string): Promise<Station[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/stations/search?q=${encodeURIComponent(query)}`);
  if (!res.ok) {
    throw new Error(`Station search failed: ${res.statusText}`);
  }
  const data = await res.json();
  return data.results || [];
}

export async function getStationFacilities(code: string): Promise<StationFacilitiesResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/stations/${encodeURIComponent(code)}/facilities`);
  if (!res.ok) {
    throw new Error(`Failed to load facilities for station ${code}`);
  }
  return res.json();
}

export async function getLiveTrainStatus(trainNumber: string, journeyDate?: string): Promise<LiveTrainStatus | null> {
  const query = journeyDate ? `?journey_date=${encodeURIComponent(journeyDate)}` : "";
  const res = await fetch(`${API_BASE_URL}/api/v1/tracking/${encodeURIComponent(trainNumber)}${query}`);
  if (res.status === 503 || res.status === 404 || res.status === 429) {
    return null;
  }
  if (!res.ok) {
    throw new Error(`Live tracking request failed (${res.status})`);
  }
  return res.json();
}

export async function createJourney(payload: JourneyCreatePayload): Promise<JourneyResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/journeys`, {
    method: "POST",
    headers: getAuthHeaders(),
    body: JSON.stringify(payload),
  });

  if (res.status === 401) {
    throw new Error("AUTH_REQUIRED");
  }
  if (!res.ok) {
    const errorBody = await res.json().catch(() => ({}));
    throw new Error(errorBody.detail || `Failed to create journey (${res.status})`);
  }
  return res.json();
}

export async function listJourneys(): Promise<JourneyResponse[]> {
  try {
    const headers = getAuthHeaders(false);
    if (!headers["Authorization"]) {
      return [];
    }
    const res = await fetch(`${API_BASE_URL}/api/v1/journeys`, { headers });
    if (!res.ok) {
      return [];
    }
    return await res.json();
  } catch {
    return [];
  }
}

export async function deleteJourney(journeyId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/v1/journeys/${encodeURIComponent(journeyId)}`, {
    method: "DELETE",
    headers: getAuthHeaders(false),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to delete journey");
  }
}

export async function listEmergencyContacts(): Promise<EmergencyContact[]> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/emergency/contacts`);
    if (!res.ok) return [];
    return await res.json();
  } catch {
    return [];
  }
}

export async function createFamilyShare(
  journeyId: string,
  durationHours = 24,
  recipientLabel = "Family Group"
): Promise<FamilyShareResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/family/shares`, {
    method: "POST",
    headers: getAuthHeaders(),
    body: JSON.stringify({
      journey_id: journeyId,
      recipient_label: recipientLabel,
      duration_hours: durationHours,
    }),
  });
  if (res.status === 401) {
    throw new Error("AUTH_REQUIRED");
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to generate family tracking link");
  }
  return res.json();
}

export async function listFamilyShares(): Promise<FamilyShareResponse[]> {
  try {
    const headers = getAuthHeaders(false);
    if (!headers["Authorization"]) return [];
    const res = await fetch(`${API_BASE_URL}/api/v1/family/shares`, { headers });
    if (!res.ok) return [];
    return await res.json();
  } catch {
    return [];
  }
}

export async function revokeFamilyShare(token: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/v1/family/shares/${encodeURIComponent(token)}/revoke`, {
    method: "POST",
    headers: getAuthHeaders(false),
  });
  if (!res.ok) {
    throw new Error("Failed to revoke share link");
  }
}

export async function getPublicFamilyTracking(token: string): Promise<PublicFamilyTrackingView | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/family/shares/${encodeURIComponent(token)}`);
    if (res.status === 404 || res.status === 410) {
      return null;
    }
    if (!res.ok) {
      throw new Error(`Failed to load tracking view (${res.status})`);
    }
    return await res.json();
  } catch {
    return null;
  }
}

export async function exploreDestination(stationCode: string): Promise<DestinationDiscoveryResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/destinations/by-station/${encodeURIComponent(stationCode)}`);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Failed to load destination guide for ${stationCode}`);
  }
  return res.json();
}

export async function searchDestinations(query = ""): Promise<Station[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/destinations/search?q=${encodeURIComponent(query)}`);
  if (!res.ok) return [];
  return res.json();
}

export async function getTrainCategoryMedia(trainType: string): Promise<TrainCategoryMediaResponse | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/destinations/media/trains/${encodeURIComponent(trainType)}`);
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function getCoachLayout(coachType = "LHB_3AC"): Promise<CoachLayout | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/coach/layouts/${encodeURIComponent(coachType)}`);
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function recalculateJourneyAlerts(journeyId: string, currentDelayMinutes = 0): Promise<DynamicAlertReschedule> {
  const res = await fetch(
    `${API_BASE_URL}/api/v1/tracking/journeys/${encodeURIComponent(journeyId)}/recalculate-alerts?current_delay_minutes=${currentDelayMinutes}`,
    {
      method: "POST",
      headers: getAuthHeaders(false),
    }
  );
  if (!res.ok) {
    throw new Error("Failed to calculate alert schedule");
  }
  return res.json();
}

// ---------------------------------------------------------------------------
// Centralized Railway Media & Visual Discovery API
// ---------------------------------------------------------------------------

export interface HeroMediaItem {
  section: string;
  headline_tag: string;
  title: string;
  caption: string;
  disclaimer?: string | null;
  media: MediaAttribution;
  retrieved_at_utc: string;
}

export interface RailwayGalleryResponse {
  total: number;
  items: HeroMediaItem[];
  attribution_summary: string;
}

export async function getHeroMedia(section: string): Promise<HeroMediaItem | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/media/hero/${encodeURIComponent(section)}`);
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function getRailwayGallery(): Promise<RailwayGalleryResponse | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/media/gallery`);
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// OpenRouter AI Assistant API (Chat, Streaming SSE, Models Discovery)
// ---------------------------------------------------------------------------

export interface AssistantHistoryMessage {
  role: "user" | "assistant";
  content: string;
}

export interface AssistantChatResponse {
  response: string;
  model_used: string;
  provider_id: string;
  used_external_llm: boolean;
  used_local_llm?: boolean;
  fallback_reason?: string | null;
  tools_called: string[];
  verified_facts_used: Record<string, unknown>;
  timestamp_utc: string;
}

export interface AssistantModelsStatus {
  provider_id?: string;
  ai_provider?: string;
  openrouter_configured: boolean;
  ollama_configured?: boolean;
  ollama_reachable?: boolean;
  base_url: string;
  configured_model: string;
  live_catalog_checked: boolean;
  configured_model_verified: boolean;
  sample_models: string[];
  health_detail?: string;
}

export async function getAssistantModels(): Promise<AssistantModelsStatus | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/assistant/models`);
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function sendAssistantChat(
  message: string,
  history: AssistantHistoryMessage[] = [],
  languageCode = "en"
): Promise<AssistantChatResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/assistant/chat`, {
    method: "POST",
    headers: getAuthHeaders(true),
    body: JSON.stringify({
      message,
      language_code: languageCode,
      conversation_history: history,
    }),
  });
  if (!res.ok) {
    throw new Error(`Assistant request failed (${res.status})`);
  }
  return res.json();
}

export interface AssistantStreamCallbacks {
  onMeta?: (meta: {
    model_used: string;
    provider_id: string;
    tools_called: string[];
    used_external_llm: boolean;
    used_local_llm?: boolean;
  }) => void;
  onDelta?: (chunk: string) => void;
  onFallback?: (data: { response: string; fallback_reason?: string }) => void;
  onDone?: () => void;
}

export async function streamAssistantChat(
  message: string,
  history: AssistantHistoryMessage[] = [],
  languageCode = "en",
  callbacks: AssistantStreamCallbacks = {},
  signal?: AbortSignal
): Promise<AssistantChatResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/assistant/chat/stream`, {
    method: "POST",
    headers: getAuthHeaders(true),
    body: JSON.stringify({
      message,
      language_code: languageCode,
      conversation_history: history,
    }),
    signal,
  });

  if (!res.ok) {
    throw new Error(`Assistant stream failed (${res.status})`);
  }

  // In test or older environments without ReadableStream body, fallback cleanly to standard JSON chat
  if (!res.body || typeof res.body.getReader !== "function") {
    return sendAssistantChat(message, history, languageCode);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let accumulated = "";
  let modelUsed = "openrouter";
  let providerId = "openrouter";
  let usedExternal = false;
  let usedLocal = false;
  let toolsCalled: string[] = [];
  let fallbackReason: string | null = null;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed.startsWith("data:")) continue;
      const jsonStr = trimmed.slice(5).trim();
      if (!jsonStr) continue;
      try {
        const evt = JSON.parse(jsonStr);
        if (evt.type === "meta") {
          modelUsed = evt.model_used || modelUsed;
          providerId = evt.provider_id || providerId;
          usedExternal = Boolean(evt.used_external_llm);
          usedLocal = Boolean(evt.used_local_llm);
          toolsCalled = Array.isArray(evt.tools_called) ? evt.tools_called : [];
          callbacks.onMeta?.({
            model_used: modelUsed,
            provider_id: providerId,
            tools_called: toolsCalled,
            used_external_llm: usedExternal,
            used_local_llm: usedLocal,
          });
        } else if (evt.type === "delta" && typeof evt.content === "string") {
          accumulated += evt.content;
          callbacks.onDelta?.(evt.content);
        } else if (evt.type === "fallback") {
          accumulated = evt.response || accumulated;
          providerId = evt.provider_id || "railguard_verified_grounding_engine";
          modelUsed = evt.model_used || "railguard_verified_grounding_engine";
          usedExternal = false;
          usedLocal = false;
          fallbackReason = evt.reason || evt.fallback_reason || null;
          callbacks.onFallback?.({ response: accumulated, fallback_reason: fallbackReason ?? undefined });
        } else if (evt.type === "done") {
          if (typeof evt.used_external_llm === "boolean") {
            usedExternal = evt.used_external_llm;
          }
          if (typeof evt.used_local_llm === "boolean") {
            usedLocal = evt.used_local_llm;
          }
          if (evt.provider_id) providerId = evt.provider_id;
          if (evt.model_used) modelUsed = evt.model_used;
          callbacks.onDone?.();
        }
      } catch {
        // Ignore malformed SSE keepalive frames
      }
    }
  }

  return {
    response: accumulated,
    model_used: modelUsed,
    provider_id: providerId,
    used_external_llm: usedExternal,
    used_local_llm: usedLocal,
    fallback_reason: fallbackReason,
    tools_called: toolsCalled,
    verified_facts_used: {},
    timestamp_utc: new Date().toISOString(),
  };
}

// ---------------------------------------------------------------------------
// OpenRouter Voice Agent API (STT, TTS, Language Support Disclosure)
// ---------------------------------------------------------------------------

export interface LanguageVoiceSupport {
  code: string;
  name: string;
  stt_supported: boolean;
  tts_support_level: "full" | "experimental_accent" | "text_fallback_recommended" | string;
  note: string;
}

export interface VoiceProvidersStatusResponse {
  active_voice_provider: string;
  active_stt_provider?: string;
  active_tts_provider?: string;
  stt_ready?: boolean;
  tts_ready?: boolean;
  stt_health_detail?: string | null;
  tts_health_detail?: string | null;
  installed_piper_voices?: string[];
  openrouter_configured: boolean;
  openrouter_base_url: string;
  stt_model: string;
  tts_model: string;
  tts_voice: string;
  valid_tts_voices: string[];
  live_catalog_checked: boolean;
  discovered_stt_models: string[];
  discovered_tts_models: string[];
  gemini_live_configured: boolean;
  language_support: LanguageVoiceSupport[];
  ai_voice_disclosure: string;
}

export interface TranscriptionResponse {
  text: string;
  detected_language?: string | null;
  provider_id: string;
  model_used: string;
  confidence_note: string;
  duration_seconds?: number | null;
}

export async function getVoiceProviders(): Promise<VoiceProvidersStatusResponse | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/voice/providers`);
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function transcribeVoiceAudio(
  audioBlob: Blob,
  languageCode = "en"
): Promise<TranscriptionResponse> {
  const mime = audioBlob.type || "audio/webm";
  const ext = mime.includes("wav")
    ? "wav"
    : mime.includes("mp3") || mime.includes("mpeg")
    ? "mp3"
    : mime.includes("ogg")
    ? "ogg"
    : mime.includes("mp4") || mime.includes("m4a")
    ? "m4a"
    : "webm";

  const form = new FormData();
  form.append("file", audioBlob, `recording.${ext}`);
  form.append("language_code", languageCode);

  const headers = getAuthHeaders(false);
  const res = await fetch(`${API_BASE_URL}/api/v1/voice/transcribe`, {
    method: "POST",
    headers,
    body: form,
  });

  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    const err = new Error(errBody.detail || `Speech transcription failed (${res.status})`);
    throw Object.assign(err, {
      status: res.status,
      retryAfter: res.headers.get("Retry-After"),
    });
  }
  return res.json();
}

export interface SpeechSynthesisResult {
  audioBlob: Blob;
  provider: string;
  model: string;
  voiceName: string;
  audioFormat: string;
  aiVoiceDisclosure: string;
  languageNote: string;
}

export async function synthesizeVoiceSpeech(
  text: string,
  languageCode = "en",
  voice?: string,
  responseFormat: "mp3" | "wav" | "opus" = "wav"
): Promise<SpeechSynthesisResult> {
  const res = await fetch(`${API_BASE_URL}/api/v1/voice/speak`, {
    method: "POST",
    headers: getAuthHeaders(true),
    body: JSON.stringify({
      text,
      language_code: languageCode,
      voice,
      response_format: responseFormat,
    }),
  });

  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody.detail || `Speech synthesis failed (${res.status})`);
  }

  const audioBlob = await res.blob();
  return {
    audioBlob,
    provider: res.headers.get("X-Voice-Provider") || "openrouter_tts",
    model: res.headers.get("X-Voice-Model") || "openrouter",
    voiceName: res.headers.get("X-Voice-Name") || voice || "",
    audioFormat: res.headers.get("X-Audio-Format") || responseFormat,
    aiVoiceDisclosure: res.headers.get("X-AI-Voice-Disclosure") || "AI-generated voice response",
    languageNote: res.headers.get("X-Language-Support-Note") || "",
  };
}
