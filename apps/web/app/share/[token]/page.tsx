"use client";

import React, { useState, useEffect, useCallback } from "react";
import { useParams } from "next/navigation";
import {
  Shield,
  Radio,
  RefreshCw,
  Lock,
  HeartHandshake,
  Clock,
  AlertTriangle,
} from "lucide-react";
import { getPublicFamilyTracking, PublicFamilyTrackingView } from "@/lib/api";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { ProvenanceBadge, ProvenanceFreshness, StatusPill } from "@/components/ui/Badge";

function formatFamilyIst(raw?: string | null): string | null {
  if (!raw || typeof raw !== "string") return null;
  const dt = new Date(raw.trim());
  if (Number.isNaN(dt.getTime())) return raw.trim();
  try {
    return (
      new Intl.DateTimeFormat("en-GB", {
        timeZone: "Asia/Kolkata",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      }).format(dt) + " IST"
    );
  } catch {
    return raw;
  }
}

export default function FamilySharePublicPage() {
  const params = useParams();
  const token = typeof params?.token === "string" ? params.token : "";

  const [trackingData, setTrackingData] = useState<PublicFamilyTrackingView | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [errorStatus, setErrorStatus] = useState<"expired_or_invalid" | "network_error" | null>(null);

  const fetchTracking = useCallback(
    async (isManualRefresh = false) => {
      if (!token) {
        setErrorStatus("expired_or_invalid");
        setIsLoading(false);
        return;
      }

      if (isManualRefresh) setIsRefreshing(true);
      else setIsLoading(true);

      try {
        const data = await getPublicFamilyTracking(token);
        if (data) {
          setTrackingData(data);
          setErrorStatus(null);
        } else {
          setErrorStatus("expired_or_invalid");
        }
      } catch {
        setErrorStatus("network_error");
      } finally {
        setIsLoading(false);
        setIsRefreshing(false);
      }
    },
    [token]
  );

  useEffect(() => {
    void fetchTracking();
  }, [fetchTracking]);

  useEffect(() => {
    if (!autoRefresh) return;
    if (trackingData && (trackingData.current_status === "ARRIVED" || trackingData.current_status === "CANCELLED")) {
      return;
    }
    const timer = window.setInterval(() => {
      if (typeof document !== "undefined" && document.hidden) return;
      void fetchTracking(true);
    }, 120_000);
    return () => window.clearInterval(timer);
  }, [autoRefresh, trackingData, fetchTracking]);

  const delayMins = trackingData?.current_delay_minutes;
  const formattedEta = formatFamilyIst(trackingData?.destination_eta);
  const formattedUpdated = formatFamilyIst(trackingData?.last_reported_time_utc);
  const isUnavailable = trackingData?.data_freshness === "UNAVAILABLE" || trackingData?.current_status === "UNAVAILABLE";

  return (
    <div className="min-h-screen bg-slate-50 text-slate-800 flex flex-col">
      {/* Header */}
      <header className="border-b border-slate-200/80 bg-white/95 backdrop-blur-md sticky top-0 z-40 shadow-xs">
        <div className="max-w-4xl mx-auto px-4 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-teal-50 border border-teal-200 flex items-center justify-center text-teal-600 shadow-xs">
              <HeartHandshake className="w-5 h-5 text-teal-600" />
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <span className="font-extrabold text-base text-slate-900 tracking-tight">RailGuard</span>
                <span className="text-[10px] uppercase font-bold bg-teal-100 text-teal-800 border border-teal-200 px-1.5 py-0.5 rounded-full">
                  Family Connect
                </span>
              </div>
              <p className="text-[10px] text-slate-500">Live Passenger Journey View</p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setAutoRefresh((v) => !v)}
              className={`px-2.5 py-1.5 rounded-xl border text-[11px] font-semibold transition-colors ${
                autoRefresh
                  ? "bg-emerald-50 border-emerald-300 text-emerald-800"
                  : "bg-white border-slate-200 text-slate-600 hover:border-slate-300"
              }`}
            >
              {autoRefresh ? "Auto: 2m ON" : "Auto: OFF"}
            </button>
            <Button
              onClick={() => void fetchTracking(true)}
              disabled={isLoading || isRefreshing}
              variant="outline"
              size="sm"
              leftIcon={<RefreshCw className={`w-3.5 h-3.5 ${isRefreshing ? "animate-spin text-teal-600" : ""}`} />}
            >
              {isRefreshing ? "Updating..." : "Refresh"}
            </Button>
          </div>
        </div>
      </header>

      {/* Main Body */}
      <main className="flex-1 max-w-4xl w-full mx-auto px-4 py-8">
        {isLoading ? (
          <div className="py-24 text-center space-y-3">
            <RefreshCw className="w-8 h-8 animate-spin text-teal-600 mx-auto" />
            <p className="text-sm text-slate-600 font-medium">Validating secure family share link...</p>
          </div>
        ) : errorStatus === "expired_or_invalid" ? (
          <Card className="p-8 text-center max-w-md mx-auto space-y-4">
            <div className="w-14 h-14 rounded-2xl bg-amber-50 text-amber-600 border border-amber-200 flex items-center justify-center mx-auto shadow-xs">
              <Lock className="w-7 h-7" />
            </div>
            <h2 className="text-xl font-bold text-slate-900">Sharing Link Inactive or Expired</h2>
            <p className="text-xs text-slate-500 leading-relaxed">
              This family tracking link was revoked by the passenger, has expired after arrival, or is no longer valid.
            </p>
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-left text-xs text-slate-600 space-y-1">
              <p className="font-semibold text-slate-800">Privacy & Protection Note:</p>
              <p className="text-[11px] text-slate-500">
                RailGuard strictly limits location access. Once a journey concludes or a passenger revokes access, all public links are permanently deactivated.
              </p>
            </div>
          </Card>
        ) : errorStatus === "network_error" ? (
          <Card className="p-8 text-center max-w-md mx-auto space-y-3">
            <AlertTriangle className="w-8 h-8 text-amber-600 mx-auto" />
            <h2 className="text-lg font-bold text-slate-900">Unable to Reach Tracking Service</h2>
            <p className="text-xs text-slate-500">Please check your connection and try refreshing.</p>
          </Card>
        ) : trackingData ? (
          <div className="space-y-6">
            {/* Passenger Journey Status Hero */}
            <Card variant="accent" className="p-6 sm:p-8 space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-6 border-b border-teal-100">
                <div>
                  <div className="flex items-center gap-2 mb-1.5">
                    <span className="font-mono font-bold text-xs bg-teal-600 text-white px-2.5 py-0.5 rounded-md">
                      {trackingData.train_number}
                    </span>
                    <span className="text-xs font-bold uppercase tracking-wider text-teal-900">
                      {trackingData.train_name}
                    </span>
                  </div>
                  <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
                    {trackingData.boarding_station} → {trackingData.destination_station}
                  </h1>
                  <p className="text-xs text-slate-600 mt-1">
                    {trackingData.current_station ? (
                      <>
                        Last reported: <strong className="text-slate-800">{trackingData.current_station}</strong>
                      </>
                    ) : (
                      <span>Live station position currently unavailable</span>
                    )}
                    {trackingData.next_station ? ` • Next: ${trackingData.next_station}` : ""}
                  </p>
                </div>

                <div className="flex sm:flex-col items-center sm:items-end justify-between gap-2 shrink-0">
                  <div className="text-right">
                    <div className="text-xs text-slate-500 font-medium">Arrival Estimate</div>
                    <div className="text-xl font-black text-teal-800">
                      {formattedEta || "Unavailable"}
                    </div>
                  </div>
                  <StatusPill
                    status={
                      isUnavailable
                        ? "warning"
                        : delayMins !== null && delayMins !== undefined && delayMins > 15
                        ? "warning"
                        : "success"
                    }
                    label={
                      delayMins === null || delayMins === undefined
                        ? `Status: ${trackingData.current_status}`
                        : delayMins > 0
                        ? `+${delayMins} min Delay`
                        : "On Time"
                    }
                  />
                </div>
              </div>

              {trackingData.is_stale && (
                <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-center gap-2">
                  <Clock className="w-4 h-4 text-amber-700 shrink-0" />
                  <span>
                    Showing stale cached telemetry{formattedUpdated ? ` from ${formattedUpdated}` : ""}
                    {trackingData.unavailable_reason ? ` (${trackingData.unavailable_reason})` : ""}.
                  </span>
                </div>
              )}

              {(trackingData.cancellation_message || trackingData.diversion_details) && (
                <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-900">
                  {trackingData.cancellation_message || trackingData.diversion_details}
                </div>
              )}

              {/* Progress Summary */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
                <div className="p-3.5 rounded-xl bg-white border border-slate-200">
                  <span className="text-[11px] text-slate-400 font-bold uppercase">From</span>
                  <p className="font-bold text-slate-900 text-sm mt-0.5">{trackingData.boarding_station}</p>
                </div>
                <div className="p-3.5 rounded-xl bg-teal-50/80 border border-teal-200/80">
                  <span className="text-[11px] text-teal-800 font-bold uppercase flex items-center gap-1">
                    <Radio className="w-3.5 h-3.5 text-teal-600" /> Current Status ({trackingData.current_status})
                  </span>
                  <p className="font-bold text-slate-900 text-sm mt-0.5">
                    {trackingData.current_station || "Telemetry Unavailable"}
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-white border border-slate-200">
                  <span className="text-[11px] text-slate-400 font-bold uppercase">To Destination</span>
                  <p className="font-bold text-slate-900 text-sm mt-0.5">{trackingData.destination_station}</p>
                </div>
              </div>
            </Card>

            {/* Privacy & Provenance Notice */}
            <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-slate-600">
              <div className="flex items-center gap-2.5">
                <Shield className="w-5 h-5 text-teal-600 shrink-0" />
                <span>
                  <strong>Privacy Guardian:</strong> {trackingData.privacy_notice}
                </span>
              </div>
              <ProvenanceBadge
                freshness={(trackingData.data_freshness as ProvenanceFreshness) || "UNAVAILABLE"}
              />
            </div>
          </div>
        ) : null}
      </main>
    </div>
  );
}
