"use client";

import React from "react";
import { ShieldCheck, Radio, AlertTriangle, Cpu, Satellite, Database, Clock, Archive } from "lucide-react";

export type ProvenanceFreshness =
  | "VERIFIED_SCHEDULE"
  | "LIVE_TELEMETRY"
  | "CACHED_VERIFIED_DATA"
  | "HISTORICAL"
  | "PHONE_GPS"
  | "AI_ESTIMATE"
  | "SANDBOX_MOCK"
  | "SANDBOX"
  | "UNAVAILABLE"
  | "FRESH"
  | "REALTIME"
  | "STALE";

interface ProvenanceBadgeProps {
  freshness: ProvenanceFreshness;
  sourceLabel?: string;
  className?: string;
}

export function ProvenanceBadge({
  freshness,
  sourceLabel,
  className = "",
}: ProvenanceBadgeProps) {
  const configs: Record<
    string,
    { label: string; icon: React.ReactNode; bg: string; text: string; border: string }
  > = {
    VERIFIED_SCHEDULE: {
      label: sourceLabel || "Verified Timetable",
      icon: <Database className="w-3 h-3 text-sky-600" />,
      bg: "bg-sky-50",
      text: "text-sky-700",
      border: "border-sky-200",
    },
    LIVE_TELEMETRY: {
      label: sourceLabel || "Live IR Telemetry",
      icon: <Radio className="w-3 h-3 text-emerald-600 animate-pulse" />,
      bg: "bg-emerald-50",
      text: "text-emerald-700",
      border: "border-emerald-200",
    },
    REALTIME: {
      label: sourceLabel || "Live IR Telemetry",
      icon: <Radio className="w-3 h-3 text-emerald-600 animate-pulse" />,
      bg: "bg-emerald-50",
      text: "text-emerald-700",
      border: "border-emerald-200",
    },
    FRESH: {
      label: sourceLabel || "Verified IR Schedule",
      icon: <ShieldCheck className="w-3 h-3 text-sky-600" />,
      bg: "bg-sky-50",
      text: "text-sky-700",
      border: "border-sky-200",
    },
    CACHED_VERIFIED_DATA: {
      label: sourceLabel || "Cached Telemetry",
      icon: <Clock className="w-3 h-3 text-amber-600" />,
      bg: "bg-amber-50",
      text: "text-amber-800",
      border: "border-amber-200",
    },
    HISTORICAL: {
      label: sourceLabel || "Historical 2017 Archival",
      icon: <Archive className="w-3 h-3 text-amber-700" />,
      bg: "bg-amber-50",
      text: "text-amber-900",
      border: "border-amber-300",
    },
    STALE: {
      label: sourceLabel || "Cached Data",
      icon: <Clock className="w-3 h-3 text-amber-600" />,
      bg: "bg-amber-50",
      text: "text-amber-800",
      border: "border-amber-200",
    },
    PHONE_GPS: {
      label: sourceLabel || "Passenger Phone GPS",
      icon: <Satellite className="w-3 h-3 text-teal-600" />,
      bg: "bg-teal-50",
      text: "text-teal-700",
      border: "border-teal-200",
    },
    AI_ESTIMATE: {
      label: sourceLabel || "AI Journey Estimate",
      icon: <Cpu className="w-3 h-3 text-purple-600" />,
      bg: "bg-purple-50",
      text: "text-purple-700",
      border: "border-purple-200",
    },
    SANDBOX_MOCK: {
      label: sourceLabel || "Dev Sandbox Mock",
      icon: <AlertTriangle className="w-3 h-3 text-orange-600" />,
      bg: "bg-orange-50",
      text: "text-orange-700",
      border: "border-orange-200",
    },
    SANDBOX: {
      label: sourceLabel || "Dev Sandbox Mock",
      icon: <AlertTriangle className="w-3 h-3 text-orange-600" />,
      bg: "bg-orange-50",
      text: "text-orange-700",
      border: "border-orange-200",
    },
    UNAVAILABLE: {
      label: sourceLabel || "Telemetry Unavailable",
      icon: <AlertTriangle className="w-3 h-3 text-slate-500" />,
      bg: "bg-slate-100",
      text: "text-slate-600",
      border: "border-slate-300",
    },
  };

  const current = configs[freshness] || configs.UNAVAILABLE;

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold border ${current.bg} ${current.text} ${current.border} ${className}`}
    >
      {current.icon}
      <span>{current.label}</span>
    </span>
  );
}

export function StatusPill({
  status,
  label,
  className = "",
}: {
  status: "success" | "warning" | "danger" | "neutral" | "info";
  label: string;
  className?: string;
}) {
  const styles = {
    success: "bg-emerald-50 text-emerald-700 border-emerald-200",
    warning: "bg-amber-50 text-amber-800 border-amber-200",
    danger: "bg-rose-50 text-rose-700 border-rose-200",
    neutral: "bg-slate-100 text-slate-700 border-slate-200",
    info: "bg-sky-50 text-sky-700 border-sky-200",
  };

  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-bold uppercase tracking-wider border ${styles[status]} ${className}`}
    >
      {label}
    </span>
  );
}
