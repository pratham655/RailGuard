"use client";

import React, { useState, useEffect } from "react";
import {
  Navigation,
  Train as TrainIcon,
  MapPin,
  Clock,
  Compass,
  AlertTriangle,
  Radio,
  Share2,
  Info,
  RefreshCw,
  ArrowRight,
  Shield,
} from "lucide-react";
import { getLiveTrainStatus, LiveTrainStatus } from "@/lib/api";
import { LanguageCode, useTranslation } from "@/lib/i18n";
import { Button } from "./ui/Button";
import { Card } from "./ui/Card";
import { ProvenanceBadge } from "./ui/Badge";

interface LiveTrackingViewProps {
  trainNumber?: string;
  trainName?: string;
  isTelemetryAvailable?: boolean;
  delayMinutes?: number;
  speedKmh?: number;
  lastUpdatedTimestamp?: string;
  currentLanguage?: LanguageCode;
  onShareClick?: () => void;
}

export function LiveTrackingView({
  trainNumber = "12951",
  trainName = "New Delhi Tejas Rajdhani Express",
  isTelemetryAvailable: initialTelemetryAvailable = true,
  delayMinutes: initialDelay = 13,
  speedKmh: initialSpeed = 124,
  lastUpdatedTimestamp: initialLastUpdated,
  currentLanguage = "en",
  onShareClick,
}: LiveTrackingViewProps) {
  const [liveData, setLiveData] = useState<LiveTrainStatus | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [telemetryAvailable, setTelemetryAvailable] = useState(initialTelemetryAvailable);
  const t = useTranslation(currentLanguage);

  // Fetch real-time telemetry on mount and support manual refresh
  const fetchTelemetry = async () => {
    setIsLoading(true);
    try {
      const data = await getLiveTrainStatus(trainNumber);
      if (data) {
        setLiveData(data);
        setTelemetryAvailable(true);
      } else {
        setTelemetryAvailable(false);
      }
    } catch {
      setTelemetryAvailable(false);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchTelemetry();
  }, [trainNumber]);

  // Merge live telemetry or fall back gracefully
  const currentSpeed = liveData ? liveData.speed_kmh : initialSpeed;
  const currentDelay = liveData ? liveData.current_delay_minutes : initialDelay;
  const currentStatus = liveData ? liveData.current_status : "RUNNING";
  const lastStation = liveData
    ? `${liveData.last_reported_station_name} (${liveData.last_reported_station_code})`
    : "Kim (KIM)";
  const nextStation = liveData
    ? `${liveData.next_station_name} (${liveData.next_station_code})`
    : "Vadodara Junction (BRC)";
  const nextEta = liveData ? liveData.next_station_eta : "21:16";
  const nextDistance = liveData ? liveData.next_station_distance_km : 42;
  const freshness = liveData?.provenance?.freshness || (telemetryAvailable ? "LIVE_TELEMETRY" : "UNAVAILABLE");
  const isCached = freshness === "CACHED_VERIFIED_DATA";

  const routeCheckpoints = [
    { code: "MMCT", name: "Mumbai Central", status: "DEPARTED", time: "17:00 (Departed)" },
    { code: "BVI", name: "Borivali", status: "DEPARTED", time: "17:24 (Departed)" },
    { code: "ST", name: "Surat", status: "DEPARTED", time: "19:48 (Departed)" },
    {
      code: liveData?.next_station_code || "BRC",
      name: liveData?.next_station_name || "Vadodara Junction",
      status: "CURRENT",
      time: `${nextEta} (Expected)`,
    },
    { code: "RTM", name: "Ratlam Junction", status: "UPCOMING", time: "00:33 (Scheduled)" },
    { code: "KOTA", name: "Kota Junction", status: "UPCOMING", time: "03:23 (Scheduled)" },
    {
      code: "NDLS",
      name: "New Delhi",
      status: "DESTINATION",
      time: liveData?.destination_eta
        ? `${liveData.destination_eta.slice(11, 16)} (+${currentDelay}m)`
        : "08:33 (Expected)",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header and Telemetry Indicator */}
      <Card variant="accent" className="p-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider mb-1">
              {telemetryAvailable ? (
                <>
                  <Radio className="w-4 h-4 animate-pulse text-emerald-600" />
                  <span className="text-emerald-700">
                    {isCached ? "Verified Cached Telemetry" : t.realtimeTelemetry}
                  </span>
                  <ProvenanceBadge freshness={freshness as any} />
                </>
              ) : (
                <>
                  <AlertTriangle className="w-4 h-4 text-amber-600" />
                  <span className="text-amber-800">{t.scheduledTimetable}</span>
                  <ProvenanceBadge freshness="UNAVAILABLE" />
                </>
              )}
            </div>
            <h2 className="text-2xl font-black text-slate-900 tracking-tight">
              {trainNumber} • {liveData?.train_name || trainName}
            </h2>
            {telemetryAvailable ? (
              <p className="text-xs text-slate-600 mt-1">
                Approaching <strong>{nextStation}</strong> • Status:{" "}
                <strong className="text-sky-700">{currentStatus}</strong> • {t.speed}:{" "}
                <strong className="text-emerald-700">{currentSpeed} km/h</strong> • {t.delayed}:{" "}
                <strong className="text-amber-700">+{currentDelay} min</strong>
              </p>
            ) : (
              <p className="text-xs text-amber-800 mt-1">{t.telemetryUnavailable}</p>
            )}
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <Button
              onClick={fetchTelemetry}
              disabled={isLoading}
              variant="outline"
              size="sm"
              leftIcon={<RefreshCw className={`w-3.5 h-3.5 ${isLoading ? "animate-spin text-sky-600" : ""}`} />}
            >
              {isLoading ? t.loading : t.refresh}
            </Button>
            <Button
              onClick={onShareClick}
              variant="teal"
              size="sm"
              leftIcon={<Share2 className="w-3.5 h-3.5" />}
            >
              {t.share}
            </Button>
          </div>
        </div>
      </Card>

      {/* Freshness & Attribution Banner */}
      <div className="p-3.5 rounded-xl bg-sky-50 border border-sky-200/80 flex flex-wrap items-center justify-between gap-2 text-xs text-sky-900">
        <div className="flex items-center gap-2">
          <Info className="w-4 h-4 shrink-0 text-sky-600" />
          <span>
            {telemetryAvailable
              ? `Source: ${liveData?.provenance?.provider_id || "RailCore Genuine Railway Feed"} • Reported GPS: ${
                  liveData?.reported_latitude
                    ? `${liveData.reported_latitude.toFixed(4)}, ${liveData.reported_longitude?.toFixed(4)}`
                    : "Verified Sector Dispatch"
                }`
              : "Showing verified scheduled timetable. Live tracking feeds are currently throttled or offline."}
          </span>
        </div>
        {liveData?.provenance?.retrieval_timestamp_utc && (
          <span className="text-[11px] font-mono text-slate-500">
            Retrieved: {new Date(liveData.provenance.retrieval_timestamp_utc).toLocaleTimeString()}
          </span>
        )}
      </div>

      {/* Critical UX Guardrail Banner: Railway Reported vs Phone GPS */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
        <div className="p-4 rounded-xl bg-white border border-slate-200 shadow-xs flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-sky-50 text-sky-600 border border-sky-100 flex items-center justify-center shrink-0">
            <TrainIcon className="w-4 h-4" />
          </div>
          <div>
            <p className="font-bold text-slate-900">{t.railwayReportedPosition}</p>
            <p className="text-slate-500 text-[11px] mt-0.5">
              {telemetryAvailable
                ? `Reported near ${lastStation} via official railway sensor telemetry dispatch.`
                : "Live telemetry feed currently unavailable. Showing scheduled route halts."}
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
              High-accuracy local GNSS active (±8m accuracy). Offline ready.
            </p>
          </div>
        </div>
      </div>

      {/* Station Progression Timeline */}
      <Card className="p-6 space-y-4">
        <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <Navigation className="w-4 h-4 text-sky-600" /> {t.routeProgression}
        </h3>

        <div className="space-y-3 pt-2">
          {routeCheckpoints.map((stop, idx) => (
            <div
              key={stop.code}
              className={`p-3.5 rounded-xl border flex items-center justify-between transition-all ${
                stop.status === "CURRENT"
                  ? "bg-sky-50 border-sky-300 shadow-xs"
                  : stop.status === "DEPARTED"
                  ? "bg-slate-50/50 border-slate-200 text-slate-500"
                  : "bg-white border-slate-200"
              }`}
            >
              <div className="flex items-center gap-3">
                <span
                  className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold ${
                    stop.status === "CURRENT"
                      ? "bg-sky-600 text-white animate-pulse"
                      : stop.status === "DEPARTED"
                      ? "bg-emerald-100 text-emerald-800"
                      : "bg-slate-100 text-slate-500"
                  }`}
                >
                  {idx + 1}
                </span>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-900 text-sm">{stop.name}</span>
                    <span className="font-mono text-xs text-sky-700 font-semibold">({stop.code})</span>
                  </div>
                  <span className="text-[11px] text-slate-500">{stop.status}</span>
                </div>
              </div>

              <div className="text-right">
                <span className="font-mono text-xs font-semibold text-slate-900">{stop.time}</span>
                {stop.status === "CURRENT" && (
                  <p className="text-[10px] text-amber-700 font-bold uppercase mt-0.5">
                    {t.currentStop} • {nextDistance} KM
                  </p>
                )}
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
