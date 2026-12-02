"use client";

import React, { useState, useEffect } from "react";
import {
  Train,
  MapPin,
  BellRing,
  Share2,
  CheckCircle2,
  Navigation,
  ChevronRight,
  ShieldAlert,
  Layers,
  Compass,
  Radio,
  Info,
  Calendar,
  Shield,
  RefreshCw,
  Search,
  Users,
  Globe2,
  Sparkles,
  ArrowRightLeft,
} from "lucide-react";
import { Card } from "./ui/Card";
import { Button } from "./ui/Button";
import { ProvenanceBadge, StatusPill } from "./ui/Badge";
import { Dialog } from "./ui/Dialog";
import { MediaImage } from "./ui/MediaImage";
import { PhotographicHero } from "./ui/PhotographicHero";
import { TravelInspirationStrip } from "./TravelInspirationStrip";
import {
  listJourneys,
  createFamilyShare,
  getLiveTrainStatusDetailed,
  searchStations,
  getTrainCategoryMedia,
  recalculateJourneyAlerts,
  Station,
  MediaAttribution,
} from "@/lib/api";
import { LanguageCode, useTranslation } from "@/lib/i18n";
import { useExtraTranslation } from "@/lib/i18n_extra";
import { useOptionalAuth } from "@/lib/auth";
import { NavTab } from "./Sidebar";

export interface JourneyData {
  journeyId?: string;
  trainNumber: string;
  trainName: string;
  trainType?: string;
  originStation: { code: string; name: string; scheduledTime?: string };
  destinationStation: { code: string; name: string; scheduledTime?: string };
  nextStation: { code: string; name: string; eta?: string | null; distanceKm?: number | null };
  currentDelayMinutes: number | null;
  destinationEta?: string | null;
  journeyDate?: string;
  countdown: { hours: number; minutes: number };
  alarmsArmed: boolean;
  activeAlarmStage: string;
  familyShareActive: boolean;
  familyShareExpiry: string | null;
  coach?: string;
  berth?: string;
  dataFreshness:
    | "VERIFIED_SCHEDULE"
    | "LIVE_TELEMETRY"
    | "CACHED_VERIFIED_DATA"
    | "HISTORICAL"
    | "AI_ESTIMATE"
    | "UNAVAILABLE"
    | "SANDBOX_MOCK"
    | "FRESH"
    | "REALTIME"
    | "STALE";
  scheduleFreshness?: "VERIFIED_SCHEDULE" | "HISTORICAL";
  providerSource: string;
  unavailableReason?: string | null;
  lastUpdatedUtc?: string | null;
  isDemo?: boolean;
}

function formatDashboardIstHHMM(raw?: string | null): string | null {
  if (!raw || typeof raw !== "string") return null;
  const s = raw.trim();
  if (!s) return null;
  if (/^\d{1,2}:\d{2}(:\d{2})?$/.test(s)) {
    const parts = s.split(":");
    return `${parts[0].padStart(2, "0")}:${parts[1]}`;
  }
  const dt = new Date(s);
  if (Number.isNaN(dt.getTime())) return s;
  try {
    return new Intl.DateTimeFormat("en-GB", {
      timeZone: "Asia/Kolkata",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    }).format(dt);
  } catch {
    return s.slice(11, 16) || s;
  }
}

interface SearchTriggerPayload {
  fromCode?: string;
  toCode?: string;
  date?: string;
  passengers?: number;
}

interface JourneyDashboardProps {
  initialData?: JourneyData | null;
  currentLanguage?: LanguageCode;
  onNavigateTab?: (tab: NavTab) => void;
  onSearchTrains?: (search: SearchTriggerPayload) => void;
  onExploreDestination?: (stationCode: string) => void;
  onOpenAssistant?: () => void;
  onOpenAuth?: () => void;
}

export function JourneyDashboard({
  initialData = null,
  currentLanguage = "en",
  onNavigateTab,
  onSearchTrains,
  onExploreDestination,
  onOpenAssistant,
  onOpenAuth,
}: JourneyDashboardProps) {
  const auth = useOptionalAuth();
  const user = auth?.user || null;
  const t = useTranslation(currentLanguage);
  const ex = useExtraTranslation(currentLanguage);

  const [journey, setJourney] = useState<JourneyData | null>(initialData);
  const [trainMedia, setTrainMedia] = useState<MediaAttribution | null>(null);

  // Journey Search Widget states
  const [fromQuery, setFromQuery] = useState("");
  const [fromCode, setFromCode] = useState("");
  const [fromSuggestions, setFromSuggestions] = useState<Station[]>([]);
  const [toQuery, setToQuery] = useState("");
  const [toCode, setToCode] = useState("");
  const [toSuggestions, setToSuggestions] = useState<Station[]>([]);
  const [travelDate, setTravelDate] = useState(() => new Date().toISOString().split("T")[0]);
  const [passengerCount, setPassengerCount] = useState(1);

  // Modals & Interactive States
  const [alarmModalOpen, setAlarmModalOpen] = useState(false);
  const [shareModalOpen, setShareModalOpen] = useState(false);
  const [shareUrl, setShareUrl] = useState<string | null>(null);
  const [shareError, setShareError] = useState<string | null>(null);
  const [isGeneratingShare, setIsGeneratingShare] = useState(false);
  const [copiedLink, setCopiedLink] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [lead45Enabled, setLead45Enabled] = useState(true);
  const [lead15Enabled, setLead15Enabled] = useState(true);
  const [geofenceEnabled, setGeofenceEnabled] = useState(true);
  const [recalcMessage, setRecalcMessage] = useState<string | null>(null);

  // Sync when initialData changes cleanly from parent
  useEffect(() => {
    if (initialData !== undefined) {
      setJourney(initialData);
    }
  }, [initialData]);

  // Load authenticated passenger's active journey from backend
  useEffect(() => {
    async function loadActive() {
      if (!auth?.isAuthenticated) return;
      try {
        const journeys = await listJourneys();
        if (journeys && journeys.length > 0) {
          const active = journeys[0];
          const liveOutcome = await getLiveTrainStatusDetailed(active.train_number, active.journey_date);
          const live = liveOutcome.status;
          const schedFresh: "VERIFIED_SCHEDULE" | "HISTORICAL" =
            active.provenance?.freshness === "HISTORICAL" ? "HISTORICAL" : "VERIFIED_SCHEDULE";

          setJourney({
            journeyId: active.journey_id,
            trainNumber: active.train_number,
            trainName: live?.train_name || active.train_name,
            originStation: {
              code: active.boarding_station.station_code,
              name: active.boarding_station.station_name,
              scheduledTime: active.boarding_station.scheduled_departure || "--:--",
            },
            destinationStation: {
              code: active.destination_station.station_code,
              name: active.destination_station.station_name,
              scheduledTime: active.destination_station.scheduled_arrival || "--:--",
            },
            nextStation: {
              code: live?.next_station_code || active.boarding_station.station_code,
              name: live?.next_station_name || active.boarding_station.station_name,
              eta: formatDashboardIstHHMM(live?.next_station_eta) || active.boarding_station.scheduled_departure || null,
              distanceKm: live?.next_station_distance_km ?? null,
            },
            currentDelayMinutes: live ? live.current_delay_minutes ?? null : null,
            destinationEta:
              formatDashboardIstHHMM(live?.destination_eta) || active.destination_station.scheduled_arrival || null,
            journeyDate: active.journey_date,
            countdown: { hours: 0, minutes: 0 },
            alarmsArmed: true,
            activeAlarmStage: "45m & 10m Destination Wake-Up Armed",
            familyShareActive: false,
            familyShareExpiry: null,
            coach: active.coach,
            berth: active.berth,
            dataFreshness: (live?.provenance?.freshness as any) || "UNAVAILABLE",
            scheduleFreshness: schedFresh,
            providerSource: live?.provenance?.provider_id || active.provenance?.provider_id || "Schedule Directory",
            unavailableReason: liveOutcome.error?.message || null,
            lastUpdatedUtc: live?.provenance?.source_timestamp_utc || live?.provenance?.retrieval_timestamp_utc || null,
            isDemo: false,
          });
        }
      } catch {
        // Retain current state gracefully
      }
    }
    loadActive();
  }, [auth?.isAuthenticated]);

  // Fetch attributed category photo for active train when available
  useEffect(() => {
    if (!journey) return;
    let cancelled = false;
    const category =
      journey.trainType ||
      (journey.trainName.toLowerCase().includes("vande bharat")
        ? "Vande Bharat"
        : journey.trainName.toLowerCase().includes("rajdhani")
        ? "Rajdhani"
        : journey.trainName.toLowerCase().includes("shatabdi")
        ? "Shatabdi"
        : "Express");
    getTrainCategoryMedia(category).then((res) => {
      if (!cancelled && res?.media) {
        setTrainMedia(res.media);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [journey?.trainNumber, journey?.trainName, journey?.trainType]);

  // Autocomplete helpers for From & To station fields using backend searchStations
  const handleFromInput = async (val: string) => {
    setFromQuery(val);
    setFromCode("");
    if (val.trim().length < 2) {
      setFromSuggestions([]);
      return;
    }
    try {
      const results = await searchStations(val.trim());
      setFromSuggestions(results.slice(0, 5));
    } catch {
      setFromSuggestions([]);
    }
  };

  const handleToInput = async (val: string) => {
    setToQuery(val);
    setToCode("");
    if (val.trim().length < 2) {
      setToSuggestions([]);
      return;
    }
    try {
      const results = await searchStations(val.trim());
      setToSuggestions(results.slice(0, 5));
    } catch {
      setToSuggestions([]);
    }
  };

  const handleSwapStations = () => {
    const tmpQ = fromQuery;
    const tmpC = fromCode;
    setFromQuery(toQuery);
    setFromCode(toCode);
    setToQuery(tmpQ);
    setToCode(tmpC);
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (onSearchTrains) {
      onSearchTrains({
        fromCode: fromCode || (fromQuery.trim().length <= 5 ? fromQuery.trim().toUpperCase() : undefined),
        toCode: toCode || (toQuery.trim().length <= 5 ? toQuery.trim().toUpperCase() : undefined),
        date: travelDate,
        passengers: passengerCount,
      });
    } else {
      onNavigateTab?.("discovery");
    }
  };

  const handleRefresh = async () => {
    if (!journey) return;
    setIsRefreshing(true);
    try {
      const outcome = await getLiveTrainStatusDetailed(journey.trainNumber, journey.journeyDate);
      const live = outcome.status;
      if (live) {
        setJourney((prev) =>
          prev
            ? {
                ...prev,
                currentDelayMinutes: live.current_delay_minutes ?? null,
                destinationEta: formatDashboardIstHHMM(live.destination_eta) || prev.destinationEta,
                nextStation: {
                  code: live.next_station_code || prev.nextStation.code,
                  name: live.next_station_name || prev.nextStation.name,
                  eta: formatDashboardIstHHMM(live.next_station_eta) || prev.nextStation.eta,
                  distanceKm: live.next_station_distance_km ?? null,
                },
                dataFreshness: live.provenance.freshness as any,
                providerSource: live.provenance.provider_id,
                unavailableReason: null,
                lastUpdatedUtc: live.provenance.source_timestamp_utc || live.provenance.retrieval_timestamp_utc || null,
              }
            : prev
        );
      } else {
        setJourney((prev) =>
          prev
            ? {
                ...prev,
                dataFreshness: "UNAVAILABLE",
                currentDelayMinutes: null,
                unavailableReason: outcome.error?.message || "Live telemetry unavailable",
              }
            : prev
        );
      }
    } catch {
      setJourney((prev) =>
        prev
          ? {
              ...prev,
              dataFreshness: "UNAVAILABLE",
              currentDelayMinutes: null,
            }
          : prev
      );
    } finally {
      setIsRefreshing(false);
    }
  };

  const handleGenerateShare = async () => {
    if (!journey) return;
    setIsGeneratingShare(true);
    setShareError(null);
    try {
      const targetId = journey.journeyId || `jrn_${journey.trainNumber}`;
      const res = await createFamilyShare(targetId, 24);
      const origin = typeof window !== "undefined" ? window.location.origin : "";
      setShareUrl(res.shareable_url || `${origin}/share/${res.share_token}`);
    } catch (err: any) {
      if (err?.message === "AUTH_REQUIRED") {
        setShareModalOpen(false);
        onOpenAuth?.();
      } else {
        setShareError(err?.message || "Please sign in to create a Family Connect share link.");
      }
    } finally {
      setIsGeneratingShare(false);
    }
  };

  const handleSaveAlarms = async () => {
    if (journey?.journeyId) {
      try {
        const res = await recalculateJourneyAlerts(journey.journeyId, journey.currentDelayMinutes ?? 0);
        setRecalcMessage(res.reschedule_reason);
      } catch {
        setRecalcMessage("Alert preferences updated locally.");
      }
    }
    setTimeout(() => {
      setAlarmModalOpen(false);
      setRecalcMessage(null);
    }, 900);
  };

  const copyToClipboard = () => {
    if (shareUrl && typeof navigator !== "undefined") {
      navigator.clipboard.writeText(shareUrl);
      setCopiedLink(true);
      setTimeout(() => setCopiedLink(false), 2500);
    }
  };

  return (
    <div className="space-y-6">
      {/* 1. Welcome Photographic Hero & Prominent Journey Search Bar */}
      <PhotographicHero
        section="dashboard"
        eyebrow={user ? `${ex.authWelcomePrefix}, ${user.display_name}` : "RailGuard Travel Platform"}
        title={
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
            {user ? `${t.welcomePassenger} — ${user.display_name}` : ex.guestWelcomeTitle}
          </h1>
        }
        subtitle={ex.guestWelcomeSubtitle}
      >
        <div className="max-w-4xl">
          {/* Search Interface Card embedded inside Hero on readable light surface */}
          <form
            onSubmit={handleSearchSubmit}
            className="bg-white rounded-2xl p-3 sm:p-4 shadow-xl border border-sky-200/50 text-slate-900 grid grid-cols-1 md:grid-cols-12 gap-3 items-end"
          >
            {/* From Station */}
            <div className="md:col-span-4 relative">
              <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-1">
                {t.sourceStation}
              </label>
              <div className="relative flex items-center">
                <MapPin className="w-4 h-4 text-sky-600 absolute left-3 pointer-events-none" />
                <input
                  type="text"
                  value={fromQuery}
                  onChange={(e) => handleFromInput(e.target.value)}
                  placeholder="City or code (e.g. MAS, Mumbai)"
                  className="w-full pl-9 pr-8 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-xs font-semibold text-slate-900 placeholder-slate-400 focus:outline-none focus:bg-white focus:border-sky-500"
                />
                <button
                  type="button"
                  onClick={handleSwapStations}
                  aria-label="Swap stations"
                  className="hidden md:flex absolute -right-4 z-20 w-7 h-7 rounded-full bg-white border border-slate-200 shadow-xs items-center justify-center text-slate-500 hover:text-sky-600"
                >
                  <ArrowRightLeft className="w-3.5 h-3.5" />
                </button>
              </div>
              {fromSuggestions.length > 0 && (
                <div className="absolute left-0 right-0 mt-1 bg-white border border-slate-200 rounded-xl shadow-xl z-40 py-1 max-h-48 overflow-y-auto">
                  {fromSuggestions.map((s) => (
                    <button
                      type="button"
                      key={s.code}
                      onClick={() => {
                        setFromQuery(`${s.name} (${s.code})`);
                        setFromCode(s.code);
                        setFromSuggestions([]);
                      }}
                      className="w-full px-3 py-2 text-left text-xs hover:bg-sky-50 flex items-center justify-between"
                    >
                      <span className="font-semibold text-slate-800">{s.name}</span>
                      <span className="font-mono font-bold text-sky-600">{s.code}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* To Station */}
            <div className="md:col-span-4 relative">
              <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-1">
                {t.destStation}
              </label>
              <div className="relative">
                <MapPin className="w-4 h-4 text-teal-600 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="text"
                  value={toQuery}
                  onChange={(e) => handleToInput(e.target.value)}
                  placeholder="City or code (e.g. MYS, NDLS)"
                  className="w-full pl-9 pr-3 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-xs font-semibold text-slate-900 placeholder-slate-400 focus:outline-none focus:bg-white focus:border-sky-500"
                />
              </div>
              {toSuggestions.length > 0 && (
                <div className="absolute left-0 right-0 mt-1 bg-white border border-slate-200 rounded-xl shadow-xl z-40 py-1 max-h-48 overflow-y-auto">
                  {toSuggestions.map((s) => (
                    <button
                      type="button"
                      key={s.code}
                      onClick={() => {
                        setToQuery(`${s.name} (${s.code})`);
                        setToCode(s.code);
                        setToSuggestions([]);
                      }}
                      className="w-full px-3 py-2 text-left text-xs hover:bg-sky-50 flex items-center justify-between"
                    >
                      <span className="font-semibold text-slate-800">{s.name}</span>
                      <span className="font-mono font-bold text-teal-600">{s.code}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Travel Date */}
            <div className="md:col-span-2">
              <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-1">
                {t.dateOfJourney}
              </label>
              <input
                type="date"
                value={travelDate}
                onChange={(e) => setTravelDate(e.target.value)}
                className="w-full px-2.5 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-xs font-semibold text-slate-900 focus:outline-none focus:bg-white focus:border-sky-500"
              />
            </div>

            {/* Search CTA + Passenger Count */}
            <div className="md:col-span-2 flex gap-2 items-end">
              <div className="w-16 shrink-0">
                <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-1">
                  <Users className="w-3 h-3 inline mr-0.5" />#
                </label>
                <select
                  aria-label={ex.passengers}
                  value={passengerCount}
                  onChange={(e) => setPassengerCount(Number(e.target.value))}
                  className="w-full px-2 py-2.5 rounded-xl bg-slate-50 border border-slate-200 text-xs font-semibold text-slate-900"
                >
                  {[1, 2, 3, 4, 5, 6].map((n) => (
                    <option key={n} value={n}>
                      {n}
                    </option>
                  ))}
                </select>
              </div>
              <Button type="submit" variant="primary" size="md" className="flex-1 h-[38px]">
                <Search className="w-4 h-4" />
              </Button>
            </div>
          </form>
        </div>
      </PhotographicHero>

      {/* 2. Active Journey Card OR Empty State */}
      {journey ? (
        <div className="space-y-4">
          {/* Provenance & Refresh Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 rounded-2xl bg-white border border-slate-200/80 shadow-xs text-xs">
            <div className="flex items-center gap-2 flex-wrap">
              <ProvenanceBadge freshness={journey.dataFreshness} sourceLabel={journey.providerSource} />
              {journey.scheduleFreshness && (
                <ProvenanceBadge
                  freshness={journey.scheduleFreshness}
                  sourceLabel={journey.scheduleFreshness === "HISTORICAL" ? "Schedule: 2017 Archival" : "Schedule: Verified"}
                />
              )}
              <span className="text-slate-300">•</span>
              <span className="text-slate-500 font-medium">{t.activeJourney}</span>
            </div>
            <div className="flex items-center gap-3">
              <button
                onClick={handleRefresh}
                disabled={isRefreshing}
                className="flex items-center gap-1.5 text-slate-600 hover:text-sky-600 font-semibold transition-colors"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${isRefreshing ? "animate-spin text-sky-600" : ""}`} />
                <span>{isRefreshing ? t.loading : t.refresh}</span>
              </button>
              <span className="text-emerald-700 font-semibold flex items-center gap-1.5 bg-emerald-50 px-2.5 py-0.5 rounded-full border border-emerald-200">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-ping" />
                {t.guardianActive}
              </span>
            </div>
          </div>

          <Card variant="accent" className="overflow-hidden">
            <div className="p-6 sm:p-8 grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
              {/* Train Photography / Neutral Visual */}
              <div className="lg:col-span-4">
                <MediaImage
                  media={trainMedia}
                  fallbackType="train"
                  title={`${journey.trainType || "Express"} Rolling Stock`}
                  className="h-44 sm:h-48 w-full shadow-xs"
                />
              </div>

              {/* Train & Route Info */}
              <div className="lg:col-span-8 space-y-5">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-5 border-b border-sky-100">
                  <div>
                    <div className="flex flex-wrap items-center gap-2 mb-1.5">
                      <span className="px-2.5 py-0.5 rounded-md bg-sky-600 text-white font-mono text-xs font-bold tracking-wider">
                        {journey.trainNumber}
                      </span>
                      <span className="text-xs font-bold uppercase tracking-wider text-sky-800">
                        {journey.trainName}
                      </span>
                    </div>
                    <h2 className="text-xl sm:text-2xl font-extrabold text-slate-900 tracking-tight">
                      {journey.originStation.name} → {journey.destinationStation.name}
                    </h2>
                    <div className="flex flex-wrap items-center gap-3 mt-2 text-xs text-slate-600">
                      <span className="flex items-center gap-1">
                        <Calendar className="w-3.5 h-3.5 text-sky-600" />
                        {journey.journeyDate || "Scheduled Service"}
                      </span>
                      {(journey.coach || journey.berth) && (
                        <>
                          <span>•</span>
                          <span className="font-semibold text-slate-800">
                            {journey.coach && (
                              <>
                                Coach: <strong className="text-sky-700">{journey.coach}</strong>
                              </>
                            )}
                            {journey.coach && journey.berth && " | "}
                            {journey.berth && (
                              <>
                                Berth: <strong className="text-sky-700">{journey.berth}</strong>
                              </>
                            )}
                          </span>
                        </>
                      )}
                    </div>
                  </div>

                  {/* Delay & Status */}
                  <div className="flex sm:flex-col items-center sm:items-end justify-between gap-2 shrink-0">
                    <div className="text-right">
                      <div className="text-xs text-slate-500 font-medium">Running Status</div>
                      <div
                        className={`text-xl font-black ${
                          journey.currentDelayMinutes === null || journey.currentDelayMinutes === undefined
                            ? "text-slate-600"
                            : journey.currentDelayMinutes > 10
                            ? "text-amber-600"
                            : "text-emerald-600"
                        }`}
                      >
                        {journey.currentDelayMinutes === null || journey.currentDelayMinutes === undefined
                          ? "Telemetry Unavailable"
                          : journey.currentDelayMinutes > 0
                          ? `+${journey.currentDelayMinutes} min`
                          : t.onTime}
                      </div>
                    </div>
                    <StatusPill
                      status={
                        journey.currentDelayMinutes === null || journey.currentDelayMinutes === undefined
                          ? "neutral"
                          : journey.currentDelayMinutes > 15
                          ? "warning"
                          : "success"
                      }
                      label={
                        journey.currentDelayMinutes === null || journey.currentDelayMinutes === undefined
                          ? "Live Unavailable"
                          : journey.currentDelayMinutes > 0
                          ? t.delayed
                          : t.onTime
                      }
                    />
                  </div>
                </div>

                {/* Route Progression */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 items-center">
                  <div className="flex items-start gap-3">
                    <div className="w-8 h-8 rounded-xl bg-sky-100 text-sky-700 flex items-center justify-center shrink-0 border border-sky-200">
                      <MapPin className="w-4 h-4" />
                    </div>
                    <div>
                      <p className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                        {t.sourceStation}
                      </p>
                      <p className="text-sm font-bold text-slate-900">{journey.originStation.name}</p>
                      <p className="text-xs font-mono font-semibold text-sky-700">
                        ({journey.originStation.code}) {journey.originStation.scheduledTime ? `• ${journey.originStation.scheduledTime}` : ""}
                      </p>
                    </div>
                  </div>

                  <div className="p-3.5 rounded-xl bg-sky-50/90 border border-sky-200/80 flex items-center gap-3">
                    <div className="w-8 h-8 rounded-xl bg-sky-600 text-white flex items-center justify-center shrink-0">
                      <Navigation className="w-4 h-4" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-[10px] font-bold text-sky-800 uppercase tracking-wider">
                        {t.currentStop}{" "}
                        {journey.nextStation.distanceKm !== null &&
                        journey.nextStation.distanceKm !== undefined &&
                        journey.nextStation.distanceKm > 0
                          ? `(${journey.nextStation.distanceKm} km)`
                          : ""}
                      </p>
                      <p className="text-xs font-bold text-slate-900 truncate">{journey.nextStation.name}</p>
                      <p className="text-[11px] font-mono text-sky-700">
                        {journey.nextStation.eta ? `ETA: ${journey.nextStation.eta}` : "ETA unavailable"}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-start gap-3 sm:justify-end text-left sm:text-right">
                    <div>
                      <p className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                        {t.destStation}
                      </p>
                      <p className="text-sm font-bold text-slate-900">{journey.destinationStation.name}</p>
                      <p className="text-xs font-mono font-semibold text-sky-700">
                        ({journey.destinationStation.code})
                        {journey.destinationEta ? ` • ${journey.destinationEta}` : ""}
                      </p>
                    </div>
                    <div className="w-8 h-8 rounded-xl bg-emerald-100 text-emerald-700 flex items-center justify-center shrink-0 border border-emerald-200">
                      <CheckCircle2 className="w-4 h-4" />
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* Journey-Aware Action Footer */}
            <div className="bg-sky-50/90 px-6 py-4 border-t border-sky-200/60 flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-3 text-xs text-sky-900 font-medium">
                <span className="flex items-center gap-1.5">
                  <BellRing className="w-4 h-4 text-sky-700 shrink-0" />
                  <span>
                    <strong>Journey Guardian:</strong> {journey.activeAlarmStage}
                  </span>
                </span>
                <button
                  onClick={() => {
                    onExploreDestination?.(journey.destinationStation.code);
                    onNavigateTab?.("destinations");
                  }}
                  className="inline-flex items-center gap-1 text-orange-700 bg-orange-50 hover:bg-orange-100 border border-orange-200 px-2.5 py-1 rounded-full text-[11px] font-bold transition-colors"
                >
                  <Globe2 className="w-3.5 h-3.5" />
                  Explore {journey.destinationStation.name}
                </button>
              </div>

              <div className="flex items-center gap-2">
                <Button
                  onClick={() => setAlarmModalOpen(true)}
                  variant="outline"
                  size="sm"
                  leftIcon={<BellRing className="w-3.5 h-3.5 text-sky-600" />}
                >
                  Configure Reminders
                </Button>
                <Button
                  onClick={() => {
                    setShareError(null);
                    setShareUrl(null);
                    setShareModalOpen(true);
                  }}
                  variant="teal"
                  size="sm"
                  leftIcon={<Share2 className="w-3.5 h-3.5 text-white" />}
                >
                  {t.share}
                </Button>
              </div>
            </div>
          </Card>
        </div>
      ) : (
        /* Inviting Guest / Empty State Card */
        <Card variant="elevated" className="p-8 text-center space-y-4">
          <div className="w-14 h-14 rounded-2xl bg-sky-50 border border-sky-200 text-sky-600 flex items-center justify-center mx-auto">
            <Train className="w-7 h-7" />
          </div>
          <div className="max-w-lg mx-auto space-y-1.5">
            <h2 className="text-xl font-extrabold text-slate-900">{t.noActiveJourneyTitle}</h2>
            <p className="text-xs sm:text-sm text-slate-500">{t.noActiveJourneyDesc}</p>
          </div>
          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <Button
              onClick={() => onNavigateTab?.("discovery")}
              variant="primary"
              size="md"
              leftIcon={<Search className="w-4 h-4" />}
            >
              {t.planJourneyAction}
            </Button>
            <Button
              onClick={() => onNavigateTab?.("destinations")}
              variant="outline"
              size="md"
              leftIcon={<Globe2 className="w-4 h-4 text-orange-500" />}
            >
              {ex.exploreDestinations}
            </Button>
            {!user && (
              <Button onClick={onOpenAuth} variant="ghost" size="md">
                {ex.signIn}
              </Button>
            )}
          </div>
        </Card>
      )}

      {/* 3. Quick Access Travel Ecosystem Grid */}
      <div>
        <h3 className="text-sm font-bold text-slate-800 mb-3 flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-sky-600" /> {ex.quickAccess}
        </h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <Card hoverable onClick={() => onNavigateTab?.("destinations")} className="p-5 flex flex-col justify-between">
            <div>
              <div className="w-10 h-10 rounded-xl bg-orange-50 text-orange-600 border border-orange-200 flex items-center justify-center mb-3">
                <Globe2 className="w-5 h-5" />
              </div>
              <h4 className="text-sm font-bold text-slate-900">{ex.exploreDestinations}</h4>
              <p className="text-xs text-slate-500 mt-1">
                Famous sights, station distances, local food specialties, and attributed travel guides.
              </p>
            </div>
            <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-xs font-semibold text-orange-600">
              <span>Discover Destinations</span>
              <ChevronRight className="w-4 h-4 rtl-flip" />
            </div>
          </Card>

          <Card hoverable onClick={() => onNavigateTab?.("tracking")} className="p-5 flex flex-col justify-between">
            <div>
              <div className="w-10 h-10 rounded-xl bg-emerald-50 text-emerald-600 border border-emerald-200 flex items-center justify-center mb-3">
                <Radio className="w-5 h-5 animate-pulse" />
              </div>
              <h4 className="text-sm font-bold text-slate-900">{t.liveTracking}</h4>
              <p className="text-xs text-slate-500 mt-1">
                Verified running status, upcoming stops, route checkpoints, and coordinate visibility.
              </p>
            </div>
            <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-xs font-semibold text-emerald-600">
              <span>View Route Status</span>
              <ChevronRight className="w-4 h-4 rtl-flip" />
            </div>
          </Card>

          <Card hoverable onClick={() => onNavigateTab?.("coach")} className="p-5 flex flex-col justify-between">
            <div>
              <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 border border-sky-200 flex items-center justify-center mb-3">
                <Layers className="w-5 h-5" />
              </div>
              <h4 className="text-sm font-bold text-slate-900">{t.coachExplorer}</h4>
              <p className="text-xs text-slate-500 mt-1">
                Schematic coach interior orientation, washrooms, and emergency window exits.
              </p>
            </div>
            <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-xs font-semibold text-sky-600">
              <span>Inspect Layout</span>
              <ChevronRight className="w-4 h-4 rtl-flip" />
            </div>
          </Card>

          <Card
            hoverable
            onClick={() => onNavigateTab?.("emergency")}
            className="p-5 flex flex-col justify-between border-rose-200 bg-rose-50/30"
          >
            <div>
              <div className="w-10 h-10 rounded-xl bg-rose-100 text-rose-600 border border-rose-200 flex items-center justify-center mb-3">
                <ShieldAlert className="w-5 h-5" />
              </div>
              <h4 className="text-sm font-bold text-slate-900">{t.emergencySafety}</h4>
              <p className="text-xs text-slate-500 mt-1">
                Instant confirmed dialing for 139 RailMadad, 112 Police, and seat dispute assistance.
              </p>
            </div>
            <div className="mt-4 pt-3 border-t border-rose-100 flex items-center justify-between text-xs font-bold text-rose-600">
              <span>Safety Helplines</span>
              <ChevronRight className="w-4 h-4 rtl-flip" />
            </div>
          </Card>
        </div>
      </div>

      {/* 3b. Scenic Railway Photography & Corridor Inspiration */}
      <TravelInspirationStrip
        onExploreSection={(sec) => {
          const tabMap: Record<string, NavTab> = {
            discovery: "discovery",
            planner: "planner",
            tracking: "tracking",
            destinations: "destinations",
            coach: "coach",
          };
          onNavigateTab?.(tabMap[sec] || "discovery");
        }}
      />

      {/* 4. Privacy & Assistant Shortcut Strip */}
      <div className="p-4 rounded-2xl bg-white border border-slate-200/80 shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-4 text-xs">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-teal-50 text-teal-600 flex items-center justify-center shrink-0 border border-teal-200">
            <Shield className="w-4 h-4" />
          </div>
          <div>
            <p className="font-bold text-slate-900">{t.privacyPolicy}</p>
            <p className="text-slate-500 mt-0.5">
              Guest browsing stays open. Location access and Family Connect sharing always require explicit consent.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {onOpenAssistant && (
            <Button onClick={onOpenAssistant} variant="outline" size="sm" leftIcon={<Sparkles className="w-3.5 h-3.5 text-purple-600" />}>
              {t.aiAssistant}
            </Button>
          )}
          <Button
            onClick={() => onNavigateTab?.("station")}
            variant="secondary"
            size="sm"
            leftIcon={<Compass className="w-3.5 h-3.5 text-sky-600" />}
          >
            {ex.stationExplorer}
          </Button>
        </div>
      </div>

      {/* Alarms Configuration Modal */}
      <Dialog
        isOpen={alarmModalOpen}
        onClose={() => setAlarmModalOpen(false)}
        title="Journey Guardian Destination Reminders"
        description="Progressive wake-up triggers automatically shift when verified train telemetry reports a delay."
        maxWidth="md"
      >
        <div className="space-y-4 text-xs">
          {recalcMessage && (
            <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 font-medium">
              {recalcMessage}
            </div>
          )}

          <div className="space-y-2.5">
            <label className="p-3.5 rounded-xl border border-slate-200 flex items-center justify-between bg-slate-50/70 cursor-pointer">
              <div className="flex items-center gap-3">
                <BellRing className="w-4 h-4 text-sky-600" />
                <div>
                  <p className="font-bold text-slate-900">45-Minute Prep Reminder</p>
                  <p className="text-slate-500 text-[11px]">Early gentle alert to pack luggage ahead of arrival.</p>
                </div>
              </div>
              <input
                type="checkbox"
                checked={lead45Enabled}
                onChange={(e) => setLead45Enabled(e.target.checked)}
                className="w-4 h-4 accent-sky-600"
              />
            </label>

            <label className="p-3.5 rounded-xl border border-slate-200 flex items-center justify-between bg-slate-50/70 cursor-pointer">
              <div className="flex items-center gap-3">
                <BellRing className="w-4 h-4 text-orange-500" />
                <div>
                  <p className="font-bold text-slate-900">15-Minute Arrival Wake-Up</p>
                  <p className="text-slate-500 text-[11px]">Priority audio reminder with delay offset.</p>
                </div>
              </div>
              <input
                type="checkbox"
                checked={lead15Enabled}
                onChange={(e) => setLead15Enabled(e.target.checked)}
                className="w-4 h-4 accent-sky-600"
              />
            </label>

            <label className="p-3.5 rounded-xl border border-slate-200 flex items-center justify-between bg-slate-50/70 cursor-pointer">
              <div className="flex items-center gap-3">
                <Navigation className="w-4 h-4 text-teal-600" />
                <div>
                  <p className="font-bold text-slate-900">5 km Proximity Geofence (Opt-In)</p>
                  <p className="text-slate-500 text-[11px]">Triggers only with explicit device GPS permission.</p>
                </div>
              </div>
              <input
                type="checkbox"
                checked={geofenceEnabled}
                onChange={(e) => setGeofenceEnabled(e.target.checked)}
                className="w-4 h-4 accent-teal-600"
              />
            </label>
          </div>

          <div className="pt-3 border-t border-slate-100 flex justify-end gap-2">
            <Button onClick={() => setAlarmModalOpen(false)} variant="ghost" size="sm">
              {t.cancel}
            </Button>
            <Button onClick={handleSaveAlarms} variant="primary" size="md">
              Save Reminder Schedule
            </Button>
          </div>
        </div>
      </Dialog>

      {/* Family Connect Share Modal */}
      <Dialog
        isOpen={shareModalOpen}
        onClose={() => setShareModalOpen(false)}
        title={t.shareJourneyProgress}
        description="Share a privacy-preserving live tracking link. Never exposes PNR, coach, or seat numbers."
        maxWidth="md"
      >
        <div className="space-y-4 text-xs">
          <div className="p-3.5 rounded-xl bg-teal-50 border border-teal-200 text-teal-900 flex items-start gap-2.5">
            <Shield className="w-4 h-4 text-teal-600 shrink-0 mt-0.5" />
            <div>
              <p className="font-bold">Consent-Based Ephemeral Link</p>
              <p className="text-teal-700 text-[11px] mt-0.5">
                Recipients do not need a RailGuard account. You can revoke access anytime from Family Connect.
              </p>
            </div>
          </div>

          {shareError && (
            <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 font-medium">
              {shareError}
            </div>
          )}

          {!shareUrl ? (
            <div className="text-center py-4">
              <Button
                onClick={handleGenerateShare}
                isLoading={isGeneratingShare}
                variant="teal"
                size="md"
                leftIcon={<Share2 className="w-4 h-4" />}
              >
                Generate Secure Tracking Link
              </Button>
            </div>
          ) : (
            <div className="space-y-3">
              <p className="font-semibold text-slate-700">Shareable Family Link:</p>
              <div className="p-2.5 rounded-xl bg-slate-50 border border-slate-200 font-mono text-xs text-slate-800 break-all select-all flex items-center justify-between gap-2">
                <span>{shareUrl}</span>
                <Button onClick={copyToClipboard} variant="outline" size="sm">
                  {copiedLink ? "Copied!" : "Copy"}
                </Button>
              </div>
            </div>
          )}

          <div className="pt-3 border-t border-slate-100 flex justify-end">
            <Button onClick={() => setShareModalOpen(false)} variant="secondary" size="md">
              {t.close}
            </Button>
          </div>
        </div>
      </Dialog>
    </div>
  );
}
