"use client";

import React, { useState, useEffect, useRef, useCallback } from "react";
import {
  Navigation,
  Train as TrainIcon,
  MapPin,
  Compass,
  AlertTriangle,
  Radio,
  Share2,
  Info,
  RefreshCw,
  Search,
  Map,
  Clock,
  Ban,
  GitBranch,
  Gauge,
} from "lucide-react";
import {
  getLiveTrainStatus,
  getLiveTrainStatusDetailed,
  getTrainRoute,
  LiveStationHalt,
  LiveTrackingErrorInfo,
  LiveTrainStatus,
  TrainRoute,
} from "@/lib/api";
import { LanguageCode, useTranslation } from "@/lib/i18n";
import { Button } from "./ui/Button";
import { Card } from "./ui/Card";
import { ProvenanceBadge, ProvenanceFreshness } from "./ui/Badge";
import { PhotographicHero } from "./ui/PhotographicHero";

interface LiveTrackingViewProps {
  trainNumber?: string;
  trainName?: string;
  isTelemetryAvailable?: boolean;
  initialLiveData?: LiveTrainStatus | null;
  lastUpdatedTimestamp?: string;
  currentLanguage?: LanguageCode;
  onShareClick?: () => void;
}

interface FormattedIstTime {
  hhmm: string | null;
  full: string | null;
}

const UNAVAILABLE_REASON_LABELS: Record<string, string> = {
  RATE_LIMITED: "Rate limit cooldown active (upstream throttling)",
  QUOTA_EXHAUSTED: "Daily free live-telemetry quota reached until reset",
  TIMEOUT: "Live telemetry provider timed out",
  NOT_RUNNING_ON_DATE: "Train is not scheduled or running on this journey date",
  UNLISTED_TRAIN: "Train is not available in RailCore live catalog",
  INVALID_TRAIN_NUMBER: "Train number format is invalid",
  NETWORK_ERROR: "Unable to reach live telemetry backend",
  UPSTREAM_ERROR: "Upstream railway feed temporarily unavailable",
  UNAVAILABLE: "Live railway telemetry currently unavailable",
};

const TERMINAL_STOP_AUTO_REFRESH_STATUSES = new Set(["ARRIVED", "CANCELLED"]);
const TERMINAL_STOP_AUTO_REFRESH_REASONS = new Set([
  "UNLISTED_TRAIN",
  "NOT_RUNNING_ON_DATE",
  "INVALID_TRAIN_NUMBER",
  "QUOTA_EXHAUSTED",
]);

function formatIstTime(raw?: string | null): FormattedIstTime {
  if (!raw || typeof raw !== "string") return { hhmm: null, full: null };
  const s = raw.trim();
  if (!s) return { hhmm: null, full: null };
  if (/^\d{1,2}:\d{2}(:\d{2})?$/.test(s)) {
    const parts = s.split(":");
    return { hhmm: `${parts[0].padStart(2, "0")}:${parts[1]}`, full: `${s} IST` };
  }
  const dt = new Date(s);
  if (Number.isNaN(dt.getTime())) {
    return { hhmm: null, full: s };
  }
  try {
    const hhmm = new Intl.DateTimeFormat("en-GB", {
      timeZone: "Asia/Kolkata",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    }).format(dt);
    const full = new Intl.DateTimeFormat("en-IN", {
      timeZone: "Asia/Kolkata",
      year: "numeric",
      month: "short",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: false,
      timeZoneName: "short",
    }).format(dt);
    return { hhmm, full: `${full} (${s})` };
  } catch {
    return { hhmm: s.slice(11, 16) || s, full: s };
  }
}

export function LiveTrackingView({
  trainNumber = "12951",
  trainName = "",
  isTelemetryAvailable: initialTelemetryAvailable = true,
  initialLiveData = null,
  currentLanguage = "en",
  onShareClick,
}: LiveTrackingViewProps) {
  const [activeTrainNumber, setActiveTrainNumber] = useState(trainNumber);
  const [trainInput, setTrainInput] = useState("");
  const [liveData, setLiveData] = useState<LiveTrainStatus | null>(initialLiveData);
  const [routeData, setRouteData] = useState<TrainRoute | null>(null);
  const [unavailableError, setUnavailableError] = useState<LiveTrackingErrorInfo | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [autoRefreshEnabled, setAutoRefreshEnabled] = useState(false);
  const [telemetryAvailable, setTelemetryAvailable] = useState(
    Boolean(initialLiveData) || initialTelemetryAvailable
  );
  const mountedRef = useRef(true);
  const requestSeqRef = useRef(0);
  const t = useTranslation(currentLanguage);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    if (trainNumber !== activeTrainNumber) {
      setLiveData(null);
      setRouteData(null);
      setUnavailableError(null);
      setActiveTrainNumber(trainNumber);
    }
  }, [trainNumber]);

  const fetchTelemetryAndRoute = useCallback(async (targetTrain: string) => {
    const reqId = ++requestSeqRef.current;
    setIsLoading(true);
    try {
      const [liveOutcome, route] = await Promise.all([
        typeof getLiveTrainStatusDetailed === "function"
          ? getLiveTrainStatusDetailed(targetTrain).catch(() => null)
          : getLiveTrainStatus(targetTrain)
              .then((status) => ({ status, error: null }))
              .catch(() => ({ status: null, error: null })),
        getTrainRoute(targetTrain).catch(() => null),
      ]);
      if (!mountedRef.current || reqId !== requestSeqRef.current) return;

      setRouteData(route || null);

      const resolvedStatus = liveOutcome?.status || null;
      const resolvedError = liveOutcome?.error || null;

      if (resolvedStatus) {
        setLiveData(resolvedStatus);
        setUnavailableError(null);
        setTelemetryAvailable(true);
        if (TERMINAL_STOP_AUTO_REFRESH_STATUSES.has(resolvedStatus.current_status)) {
          setAutoRefreshEnabled(false);
        }
      } else {
        setLiveData(null);
        setUnavailableError(
          resolvedError || {
            reason: "UNAVAILABLE",
            message: t.telemetryUnavailable,
            telemetry_freshness: "UNAVAILABLE",
          }
        );
        setTelemetryAvailable(false);
        if (resolvedError?.reason && TERMINAL_STOP_AUTO_REFRESH_REASONS.has(resolvedError.reason)) {
          setAutoRefreshEnabled(false);
        }
      }
    } catch {
      if (!mountedRef.current || reqId !== requestSeqRef.current) return;
      setLiveData(null);
      setUnavailableError({
        reason: "NETWORK_ERROR",
        message: "Unable to query live telemetry.",
        telemetry_freshness: "UNAVAILABLE",
      });
      setTelemetryAvailable(false);
    } finally {
      if (mountedRef.current && reqId === requestSeqRef.current) {
        setIsLoading(false);
      }
    }
  }, [t.telemetryUnavailable]);

  useEffect(() => {
    if (initialLiveData) return;
    if (initialTelemetryAvailable) {
      fetchTelemetryAndRoute(activeTrainNumber);
    } else {
      setLiveData(null);
      setTelemetryAvailable(false);
    }
  }, [activeTrainNumber, initialTelemetryAvailable, initialLiveData, fetchTelemetryAndRoute]);

  // Opt-in quota-safe auto-refresh: >= 120s interval, paused when hidden, stops on terminal states
  useEffect(() => {
    if (!autoRefreshEnabled) return;
    if (liveData && TERMINAL_STOP_AUTO_REFRESH_STATUSES.has(liveData.current_status)) return;
    if (unavailableError?.reason && TERMINAL_STOP_AUTO_REFRESH_REASONS.has(unavailableError.reason)) return;

    const timer = window.setInterval(() => {
      if (typeof document !== "undefined" && document.hidden) return;
      fetchTelemetryAndRoute(activeTrainNumber);
    }, 120_000);

    return () => {
      window.clearInterval(timer);
    };
  }, [autoRefreshEnabled, activeTrainNumber, liveData, unavailableError, fetchTelemetryAndRoute]);

  const handleTrackSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = trainInput.trim();
    if (!trimmed) return;
    setLiveData(null);
    setRouteData(null);
    setUnavailableError(null);
    setTrainInput("");
    if (trimmed === activeTrainNumber) {
      fetchTelemetryAndRoute(trimmed);
    } else {
      setActiveTrainNumber(trimmed);
    }
  };

  const hasLiveData = Boolean(liveData);
  const telemetryFreshness: ProvenanceFreshness =
    (liveData?.provenance?.freshness as ProvenanceFreshness) || (hasLiveData ? "LIVE_TELEMETRY" : "UNAVAILABLE");
  const isCached = telemetryFreshness === "CACHED_VERIFIED_DATA";
  const isStale = Boolean(liveData?.is_stale || liveData?.provenance?.is_stale);

  const routeProvenanceObj = routeData?.provenance || null;
  const routeFreshnessRaw =
    routeData?.data_freshness ||
    routeProvenanceObj?.freshness ||
    unavailableError?.route_provenance?.freshness ||
    null;
  const isHistoricalRoute = Boolean(
    routeData?.is_historical_archival ||
      routeFreshnessRaw === "HISTORICAL" ||
      unavailableError?.route_provenance?.is_historical_archival
  );
  // When RailCore supplies its own station sequence, that live sequence is rendered
  // instead of the database route. Do not badge the unused archival fallback as the
  // active schedule in that case.
  const hasLiveStationProgression = Boolean(liveData?.live_halts?.length);
  const isHistoricalScheduleDisplayed = isHistoricalRoute && !hasLiveStationProgression;
  const scheduleFreshness: ProvenanceFreshness | null = isHistoricalScheduleDisplayed
    ? "HISTORICAL"
    : routeData && !isHistoricalRoute
    ? "VERIFIED_SCHEDULE"
    : unavailableError?.route_provenance && !isHistoricalRoute
    ? "VERIFIED_SCHEDULE"
    : null;

  const hasGenuineCoords =
    typeof liveData?.reported_latitude === "number" &&
    typeof liveData?.reported_longitude === "number" &&
    Number.isFinite(liveData.reported_latitude) &&
    Number.isFinite(liveData.reported_longitude);

  const lastUpdateTime = formatIstTime(
    liveData?.provenance?.source_timestamp_utc || liveData?.last_reported_time || liveData?.provenance?.retrieval_timestamp_utc
  );
  const nextEtaFormatted = formatIstTime(liveData?.next_station_eta);
  const destEtaFormatted = formatIstTime(liveData?.destination_eta);

  const currentStatus = liveData?.current_status || null;
  const isDisrupted = Boolean(
    liveData?.is_cancelled ||
      liveData?.is_diverted ||
      currentStatus === "CANCELLED" ||
      currentStatus === "DIVERTED" ||
      currentStatus === "RESCHEDULED" ||
      currentStatus === "NOT_STARTED"
  );

  // Build station progression checkpoints: prefer RailCore's live station halts when available
  const liveStops: LiveStationHalt[] = liveData?.live_halts || [];
  const usingLiveStops = liveStops.length > 0;

  const routeCheckpoints = usingLiveStops
    ? liveStops.map((st, idx) => {
        const etaFmt = formatIstTime(st.eta || st.etd || st.scheduled_arrival || st.scheduled_departure);
        const delayVal = st.delay_arrival_minutes ?? st.delay_departure_minutes ?? null;
        return {
          key: `${st.station_code}_${st.sequence ?? idx}`,
          code: st.station_code,
          name: st.station_name,
          status: st.status || (st.has_departed ? "DEPARTED" : st.has_arrived ? "AT_STATION" : "UPCOMING"),
          time: etaFmt.hhmm || "--:--",
          fullTime: etaFmt.full,
          delayMinutes: delayVal,
          platform: st.platform_number,
          distanceKm: st.distance_km,
        };
      })
    : routeData?.halts?.length
    ? routeData.halts.map((halt, idx) => {
        const isOrigin = idx === 0;
        const isDest = idx === routeData.halts.length - 1;
        const isNext = Boolean(liveData?.next_station_code && halt.station_code === liveData.next_station_code);
        const schedFmt = formatIstTime(halt.scheduled_arrival || halt.scheduled_departure);
        return {
          key: `${halt.station_code}_${idx}`,
          code: halt.station_code,
          name: halt.station_name,
          status: isNext ? "NEXT_STOP" : isDest ? "DESTINATION" : isOrigin ? "ORIGIN" : "SCHEDULED_HALT",
          time: schedFmt.hhmm || "--:--",
          fullTime: schedFmt.full,
          delayMinutes: null as number | null,
          platform: halt.platform || null,
          distanceKm: halt.distance_from_origin_km,
        };
      })
    : [];

  const reasonCode = unavailableError?.reason || "UNAVAILABLE";
  const reasonHuman = UNAVAILABLE_REASON_LABELS[reasonCode] || unavailableError?.message || t.telemetryUnavailable;

  return (
    <div className="space-y-6">
      <PhotographicHero
        section="tracking"
        compact
        eyebrow="Live Corridor Intelligence"
        title="Real-Time Train Position & Station Progress"
        subtitle="Track live railway telemetry, station halt progression, disruptions, and route provenance transparently."
        disclaimer="Illustrative railway visual; refer strictly to telemetry cards below for verified position."
      />

      {/* Header & Track Another Train Bar */}
      <Card variant="accent" className="p-6 space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2 text-xs font-bold uppercase tracking-wider">
              {isLoading && !hasLiveData ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin text-sky-600" />
                  <span className="text-sky-700">Fetching Live Telemetry...</span>
                </>
              ) : hasLiveData ? (
                <>
                  <Radio
                    className={`w-4 h-4 ${
                      isStale ? "text-amber-600" : "animate-pulse text-emerald-600"
                    }`}
                  />
                  <span className={isStale ? "text-amber-800" : isCached ? "text-amber-700" : "text-emerald-700"}>
                    {isStale
                      ? "Stale Cached Telemetry"
                      : isCached
                      ? "Cached Telemetry Snapshot"
                      : t.realtimeTelemetry}
                  </span>
                  <ProvenanceBadge freshness={telemetryFreshness} />
                </>
              ) : (
                <>
                  <AlertTriangle className="w-4 h-4 text-amber-600" />
                  <span className="text-amber-800">{t.scheduledTimetable}</span>
                  <ProvenanceBadge freshness="UNAVAILABLE" />
                </>
              )}

              {scheduleFreshness && (
                <ProvenanceBadge
                  freshness={scheduleFreshness}
                  sourceLabel={isHistoricalScheduleDisplayed ? "Schedule: 2017 Archival" : "Schedule: Verified"}
                />
              )}
            </div>

            <h2 className="text-2xl font-black text-slate-900 tracking-tight">
              {activeTrainNumber}
              {(liveData?.train_name || routeData?.train_name || trainName)
                ? ` • ${liveData?.train_name || routeData?.train_name || trainName}`
                : ""}
            </h2>

            {/* Honest Status Summary or Loading Skeleton */}
            {isLoading && !hasLiveData ? (
              <div className="flex items-center gap-2 pt-1" aria-label="Loading live telemetry">
                <div className="h-3.5 w-40 bg-slate-200 rounded animate-pulse" />
                <div className="h-3.5 w-24 bg-slate-200 rounded animate-pulse" />
              </div>
            ) : hasLiveData && liveData ? (
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-700">
                <span>
                  Status: <strong className="text-sky-700">{liveData.current_status}</strong>
                  {liveData.status_text ? ` (${liveData.status_text})` : ""}
                </span>
                {liveData.next_station_name && (
                  <span>
                    • Next: <strong>{liveData.next_station_name} ({liveData.next_station_code})</strong>
                    {liveData.platform_number ? ` [PF ${liveData.platform_number}]` : ""}
                  </span>
                )}
                {liveData.current_delay_minutes !== null && liveData.current_delay_minutes !== undefined && (
                  <span>
                    • Delay:{" "}
                    <strong className={liveData.current_delay_minutes > 0 ? "text-amber-700" : "text-emerald-700"}>
                      {liveData.current_delay_minutes > 0 ? `+${liveData.current_delay_minutes} min` : "0 min (On Time)"}
                    </strong>
                  </span>
                )}
                {liveData.speed_kmh !== null && liveData.speed_kmh !== undefined && (
                  <span>
                    • Speed: <strong className="text-emerald-700">{liveData.speed_kmh} km/h</strong>
                  </span>
                )}
              </div>
            ) : (
              <p className="text-xs text-amber-800 font-medium">
                {unavailableError?.message || t.telemetryUnavailable}
                {unavailableError?.retry_after_seconds
                  ? ` (Retry available in ${unavailableError.retry_after_seconds}s)`
                  : ""}
              </p>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <form onSubmit={handleTrackSubmit} className="flex items-center gap-1.5">
              <div className="relative">
                <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={trainInput}
                  onChange={(e) => setTrainInput(e.target.value)}
                  placeholder="Train # (e.g. 12951)"
                  className="w-36 pl-8 pr-2 py-1.5 rounded-xl bg-white border border-slate-300 text-xs text-slate-900 focus:outline-none focus:border-sky-500"
                />
              </div>
              <Button type="submit" variant="secondary" size="sm">
                Track
              </Button>
            </form>

            <Button
              onClick={() => fetchTelemetryAndRoute(activeTrainNumber)}
              disabled={isLoading}
              variant="outline"
              size="sm"
              leftIcon={<RefreshCw className={`w-3.5 h-3.5 ${isLoading ? "animate-spin text-sky-600" : ""}`} />}
            >
              {isLoading ? t.loading : t.refresh}
            </Button>

            <button
              type="button"
              onClick={() => setAutoRefreshEnabled((v) => !v)}
              className={`px-2.5 py-1.5 rounded-xl border text-[11px] font-semibold transition-colors ${
                autoRefreshEnabled
                  ? "bg-emerald-50 border-emerald-300 text-emerald-800"
                  : "bg-white border-slate-200 text-slate-600 hover:border-slate-300"
              }`}
              title="Optional auto-refresh every 120 seconds (paused while hidden or terminal)"
            >
              {autoRefreshEnabled ? "Auto: 2m ON" : "Auto: OFF"}
            </button>

            <Button onClick={onShareClick} variant="teal" size="sm" leftIcon={<Share2 className="w-3.5 h-3.5" />}>
              {t.share}
            </Button>
          </div>
        </div>

        {/* Truthful Telemetry Detail Grid (Only when live/cached telemetry exists) */}
        {hasLiveData && liveData && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-3 border-t border-sky-100 text-xs">
            <div className="p-3 rounded-xl bg-white border border-slate-200">
              <p className="text-[10px] font-bold uppercase text-slate-400">Last Known Station</p>
              <p className="font-bold text-slate-900 mt-0.5 truncate">
                {liveData.last_reported_station_name
                  ? `${liveData.last_reported_station_name} (${liveData.last_reported_station_code})`
                  : "Unavailable"}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-white border border-slate-200">
              <p className="text-[10px] font-bold uppercase text-slate-400">Next Stop & Distance</p>
              <p className="font-bold text-slate-900 mt-0.5 truncate">
                {liveData.next_station_name
                  ? `${liveData.next_station_name} (${liveData.next_station_code})`
                  : "Unavailable"}
              </p>
              <p className="text-[11px] text-slate-500">
                {liveData.next_station_distance_km !== null && liveData.next_station_distance_km !== undefined
                  ? `${liveData.next_station_distance_km} km away`
                  : "Distance unavailable"}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-white border border-slate-200">
              <p className="text-[10px] font-bold uppercase text-slate-400">Expected Arrival (IST)</p>
              <p className="font-bold text-slate-900 mt-0.5" title={nextEtaFormatted.full || undefined}>
                {nextEtaFormatted.hhmm ? `Next: ${nextEtaFormatted.hhmm} IST` : "Next ETA: Unavailable"}
              </p>
              <p className="text-[11px] text-slate-500" title={destEtaFormatted.full || undefined}>
                {destEtaFormatted.hhmm ? `Dest: ${destEtaFormatted.hhmm} IST` : "Dest ETA: Unavailable"}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-white border border-slate-200">
              <p className="text-[10px] font-bold uppercase text-slate-400">Route Progress</p>
              <p className="font-bold text-slate-900 mt-0.5 flex items-center gap-1">
                <Gauge className="w-3.5 h-3.5 text-sky-600" />
                {liveData.route_progress_percentage !== null && liveData.route_progress_percentage !== undefined
                  ? `${liveData.route_progress_percentage}%`
                  : "Unavailable"}
              </p>
              {liveData.route_progress_percentage !== null && liveData.route_progress_percentage !== undefined && (
                <div className="w-full h-1.5 bg-slate-100 rounded-full mt-1.5 overflow-hidden">
                  <div
                    className="h-full bg-sky-600 rounded-full"
                    style={{ width: `${Math.min(100, Math.max(0, liveData.route_progress_percentage))}%` }}
                  />
                </div>
              )}
            </div>
          </div>
        )}
      </Card>

      {/* Disruption Warning Banners */}
      {isDisrupted && liveData && (
        <div
          className={`p-4 rounded-xl border flex items-start gap-3 text-xs ${
            liveData.is_cancelled || currentStatus === "CANCELLED"
              ? "bg-rose-50 border-rose-300 text-rose-900"
              : currentStatus === "NOT_STARTED"
              ? "bg-sky-50 border-sky-300 text-sky-900"
              : "bg-amber-50 border-amber-300 text-amber-900"
          }`}
        >
          {liveData.is_cancelled || currentStatus === "CANCELLED" ? (
            <Ban className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
          ) : liveData.is_diverted || currentStatus === "DIVERTED" ? (
            <GitBranch className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
          ) : (
            <Clock className="w-5 h-5 text-sky-700 shrink-0 mt-0.5" />
          )}
          <div className="space-y-0.5">
            <p className="font-bold uppercase tracking-wider">
              {liveData.is_cancelled || currentStatus === "CANCELLED"
                ? "Service Cancelled Notice"
                : liveData.is_diverted || currentStatus === "DIVERTED"
                ? "Route Diversion Notice"
                : currentStatus === "RESCHEDULED"
                ? `Rescheduled Service Notice${liveData.rescheduled_minutes ? ` (+${liveData.rescheduled_minutes} min)` : ""}`
                : "Not Yet Departed (NOT_STARTED)"}
            </p>
            <p>
              {liveData.cancellation_message ||
                liveData.diversion_details ||
                liveData.status_text ||
                (currentStatus === "NOT_STARTED"
                  ? "This train has not started its run yet for the selected journey date."
                  : `Current upstream status reported as ${currentStatus}. Check official NTES announcements.`)}
            </p>
          </div>
        </div>
      )}

      {/* Stale Cache Notice */}
      {hasLiveData && isStale && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-300 text-amber-900 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-2">
            <Clock className="w-4 h-4 shrink-0 text-amber-700" />
            <span>
              <strong>Stale Cached Telemetry:</strong> Upstream telemetry is currently unavailable (
              {UNAVAILABLE_REASON_LABELS[liveData?.unavailable_reason || ""] || liveData?.unavailable_reason || "throttled"}
              ). Showing cached snapshot from{" "}
              <strong title={lastUpdateTime.full || undefined}>{lastUpdateTime.hhmm ? `${lastUpdateTime.hhmm} IST` : "earlier"}</strong>{" "}
              — information is cached and may no longer reflect the train&apos;s actual position.
            </span>
          </div>
          <ProvenanceBadge freshness="CACHED_VERIFIED_DATA" sourceLabel="Stale Cache" />
        </div>
      )}

      {/* Attribution & Freshness Banner */}
      <div className="p-3.5 rounded-xl bg-sky-50 border border-sky-200/80 flex flex-wrap items-center justify-between gap-2 text-xs text-sky-900">
        <div className="flex items-center gap-2">
          <Info className="w-4 h-4 shrink-0 text-sky-600" />
          <span>
            {hasLiveData
              ? `Telemetry Source: ${liveData?.provenance?.provider_id || "railcore_live_telemetry"} • Coordinates: ${
                  hasGenuineCoords
                    ? `${liveData!.reported_latitude!.toFixed(4)}, ${liveData!.reported_longitude!.toFixed(4)}`
                    : "GPS coordinates not reported by telemetry feed"
                }`
              : isHistoricalRoute
              ? `Live Telemetry Unavailable (${reasonHuman}). Static route below is a 2017 historical archival baseline — not verified current timings or live running data.`
              : routeData
              ? `Live Telemetry Unavailable (${reasonHuman}). Showing static schedule reference.`
              : `Live Telemetry Unavailable (${reasonHuman}).`}
          </span>
        </div>
        {lastUpdateTime.full && (
          <time
            dateTime={liveData?.provenance?.source_timestamp_utc || liveData?.last_reported_time || undefined}
            title={lastUpdateTime.full}
            className="text-[11px] font-mono text-slate-600"
          >
            Updated: {lastUpdateTime.hhmm ? `${lastUpdateTime.hhmm} IST` : lastUpdateTime.full}
          </time>
        )}
      </div>

      {isHistoricalScheduleDisplayed && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 text-amber-600" />
            <span>
              <strong>Historical 2017 Archival Route Disclaimer:</strong> Static route reference comes from{" "}
              {routeData?.dataset_version || unavailableError?.route_provenance?.dataset_version || "OGD-2017"} archival data, strictly separate from live telemetry. Confirm current schedules on NTES.
            </span>
          </div>
          <ProvenanceBadge freshness="HISTORICAL" sourceLabel="Historical 2017 Archival" />
        </div>
      )}

      {isHistoricalRoute && hasLiveStationProgression && (
        <div className="p-3 rounded-xl bg-sky-50 border border-sky-200 text-sky-800 text-xs flex items-center gap-2">
          <Radio className="w-4 h-4 shrink-0 text-sky-600" />
          <span>
            Live station progression is sourced from current railway telemetry; the historical timetable fallback is not used for this view.
          </span>
        </div>
      )}

      {/* Conditional Live Coordinate Map */}
      {hasGenuineCoords ? (
        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Map className="w-4 h-4 text-sky-600" /> Reported Train Position Map
            </h3>
            <span className="text-[11px] font-mono text-slate-500">
              {liveData!.reported_latitude!.toFixed(4)}, {liveData!.reported_longitude!.toFixed(4)}
            </span>
          </div>
          <div className="rounded-xl overflow-hidden border border-slate-200 h-60 bg-slate-100">
            <iframe
              title="Live Train Reported Coordinates Map"
              className="w-full h-full border-0"
              loading="lazy"
              src={`https://www.openstreetmap.org/export/embed.html?bbox=${liveData!.reported_longitude! - 0.15},${
                liveData!.reported_latitude! - 0.15
              },${liveData!.reported_longitude! + 0.15},${liveData!.reported_latitude! + 0.15}&layer=mapnik&marker=${
                liveData!.reported_latitude
              },${liveData!.reported_longitude}`}
            />
          </div>
        </Card>
      ) : (
        <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-600 flex items-center gap-2.5">
          <MapPin className="w-4 h-4 text-slate-400 shrink-0" />
          <span>
            Map unavailable: live GPS latitude/longitude coordinates have not been supplied for train {activeTrainNumber}. RailGuard never invents train GPS positions.
          </span>
        </div>
      )}

      {/* Critical UX Guardrail Banner: Railway Reported vs Phone GPS */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
        <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-sky-50 text-sky-600 border border-sky-100 flex items-center justify-center shrink-0">
            <TrainIcon className="w-4 h-4" />
          </div>
          <div>
            <p className="font-bold text-slate-900">{t.railwayReportedPosition}</p>
            <p className="text-slate-500 text-[11px] mt-0.5">
              {hasLiveData && liveData?.last_reported_station_name
                ? `Last reported near ${liveData.last_reported_station_name} (${liveData.last_reported_station_code}).`
                : `Live railway feed unavailable (${reasonHuman}).`}
            </p>
          </div>
        </div>

        <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-teal-50 text-teal-600 border border-teal-100 flex items-center justify-center shrink-0">
            <Compass className="w-4 h-4" />
          </div>
          <div>
            <p className="font-bold text-slate-900">{t.passengerPhoneGps}</p>
            <p className="text-slate-500 text-[11px] mt-0.5">
              On-device GNSS is kept strictly separate from upstream railway telemetry and requires explicit user permission.
            </p>
          </div>
        </div>
      </div>

      {/* Station Progression Timeline */}
      <Card className="p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Navigation className="w-4 h-4 text-sky-600" /> {t.routeProgression}
          </h3>
          <div className="flex flex-wrap items-center gap-2">
            {usingLiveStops ? (
              <span className="text-[11px] font-semibold text-emerald-700 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded-full">
                Live Halt Progression ({liveStops.length} stops)
              </span>
            ) : routeData ? (
              <span className="text-[11px] font-semibold text-slate-600 bg-slate-100 border border-slate-200 px-2 py-0.5 rounded-full">
                Static Schedule Reference ({isHistoricalRoute ? "2017 Archival Baseline" : "Verified Schedule"})
              </span>
            ) : null}
          </div>
        </div>

        {isLoading && routeCheckpoints.length === 0 ? (
          <div className="space-y-2.5 pt-2">
            {[1, 2, 3].map((n) => (
              <div key={n} className="h-14 rounded-xl bg-slate-100 animate-pulse" />
            ))}
          </div>
        ) : routeCheckpoints.length === 0 ? (
          <p className="text-xs text-slate-500 py-4">
            Station halt sequence unavailable for train {activeTrainNumber}.
          </p>
        ) : (
          <div className="space-y-3 pt-2">
            {routeCheckpoints.map((stop, idx) => (
              <div
                key={stop.key}
                className={`p-3.5 rounded-xl border flex items-center justify-between gap-3 transition-all ${
                  stop.status === "AT_STATION" || stop.status === "NEXT_STOP"
                    ? "bg-sky-50 border-sky-300 shadow-xs"
                    : stop.status === "DEPARTED"
                    ? "bg-slate-50/70 border-slate-200 text-slate-600"
                    : stop.status === "CANCELLED"
                    ? "bg-rose-50/70 border-rose-200"
                    : "bg-white border-slate-200"
                }`}
              >
                <div className="flex items-center gap-3 min-w-0">
                  <span
                    className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold shrink-0 ${
                      stop.status === "AT_STATION" || stop.status === "NEXT_STOP"
                        ? "bg-sky-600 text-white"
                        : stop.status === "DEPARTED"
                        ? "bg-emerald-100 text-emerald-800"
                        : "bg-slate-100 text-slate-600"
                    }`}
                  >
                    {idx + 1}
                  </span>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-bold text-slate-900 text-sm truncate">{stop.name}</span>
                      <span className="font-mono text-xs text-sky-700 font-semibold">({stop.code})</span>
                      {stop.platform && (
                        <span className="text-[10px] font-mono font-bold px-1.5 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200">
                          PF {stop.platform}
                        </span>
                      )}
                    </div>
                    <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                      <span className="font-semibold">{stop.status}</span>
                      {stop.distanceKm !== null && stop.distanceKm !== undefined && (
                        <span>• {stop.distanceKm} km</span>
                      )}
                      {stop.delayMinutes !== null && stop.delayMinutes !== undefined && stop.delayMinutes > 0 && (
                        <span className="text-amber-700 font-semibold">• +{stop.delayMinutes}m</span>
                      )}
                    </div>
                  </div>
                </div>

                <div className="text-right shrink-0">
                  <span className="font-mono text-xs font-semibold text-slate-900" title={stop.fullTime || undefined}>
                    {stop.time}
                  </span>
                  {stop.status === "NEXT_STOP" &&
                    liveData?.next_station_distance_km !== null &&
                    liveData?.next_station_distance_km !== undefined && (
                      <p className="text-[10px] text-amber-700 font-bold uppercase mt-0.5">
                        {t.currentStop} • {liveData.next_station_distance_km} KM
                      </p>
                    )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
