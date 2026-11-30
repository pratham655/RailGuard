"use client";

import React, { useState } from "react";
import {
  PhoneCall,
  ShieldAlert,
  AlertTriangle,
  HeartPulse,
  Flame,
  UserX,
  Baby,
  ExternalLink,
  Shield,
  CheckCircle2,
  X,
} from "lucide-react";
import { LanguageCode, TRANSLATIONS } from "@/lib/i18n";

interface EmergencyCentreProps {
  currentLanguage?: LanguageCode;
  onOpenSeatDispute?: () => void;
  trainNumber?: string;
  coach?: string;
  berth?: string;
}

interface PendingCall {
  serviceName: string;
  number: string;
}

export function EmergencyCentre({
  currentLanguage = "en",
  onOpenSeatDispute,
  trainNumber = "12951",
  coach = "B4",
  berth = "34",
}: EmergencyCentreProps) {
  const t = TRANSLATIONS[currentLanguage] || TRANSLATIONS.en;
  const [pendingCall, setPendingCall] = useState<PendingCall | null>(null);

  const handleInitiateCall = (serviceName: string, number: string) => {
    // Accidental call prevention: Always require confirmation
    setPendingCall({ serviceName, number });
  };

  const handleConfirmCall = () => {
    if (pendingCall) {
      window.location.href = `tel:${pendingCall.number}`;
      setPendingCall(null);
    }
  };

  return (
    <div className="space-y-8">
      {/* Emergency Header Banner */}
      <div className="p-6 rounded-2xl bg-gradient-to-r from-red-950/80 via-red-900/50 to-gray-950 border border-red-700/50 shadow-2xl">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div>
            <div className="flex items-center gap-2 text-xs font-bold text-red-400 uppercase tracking-widest mb-1.5">
              <ShieldAlert className="w-4 h-4 animate-pulse" />
              <span>PASSENGER SAFETY & EMERGENCY MODE</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight">
              {t.emergencyModeTitle}
            </h1>
            <p className="text-sm text-red-200/90 mt-1 max-w-2xl">
              {t.emergencyModeSubtitle}
            </p>
          </div>

          <div className="p-4 rounded-xl bg-black/60 border border-red-800/60 text-xs text-gray-300 space-y-1">
            <p className="text-red-400 font-bold uppercase tracking-wider text-[11px]">Active Journey Context</p>
            <p className="text-slate-900 font-semibold">Train {trainNumber} • Coach {coach} • Berth {berth}</p>
            <p className="text-gray-400 text-[11px]">Last Reported: Vadodara Junction (BRC)</p>
          </div>
        </div>
      </div>

      {/* Two Primary Emergency Lifelines */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {/* RailMadad 139 */}
        <div className="p-6 rounded-2xl bg-gradient-to-br from-blue-950/70 to-gray-900/90 border border-blue-600/50 shadow-xl flex flex-col justify-between space-y-4">
          <div>
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-blue-400 uppercase tracking-wider">Indian Railways Official</span>
              <span className="px-2 py-0.5 rounded text-[10px] bg-blue-500/20 text-blue-300 font-bold">24x7 Verified</span>
            </div>
            <h2 className="text-xl font-bold text-slate-900 mt-1">Railway Security & Assistance (RailMadad)</h2>
            <p className="text-xs text-gray-400 mt-1.5">
              Onboard security escort, medical emergency on train, cleanliness, catering & seat disputes.
            </p>
          </div>
          <div className="flex items-center justify-between pt-2 border-t border-slate-200">
            <span className="font-mono text-3xl font-black text-blue-400">139</span>
            <button
              onClick={() => handleInitiateCall("Indian Railways (RailMadad)", "139")}
              className="px-6 py-3 rounded-xl bg-blue-600 hover:bg-blue-500 text-slate-900 font-bold text-sm transition-all flex items-center gap-2 shadow-lg shadow-blue-600/30"
            >
              <PhoneCall className="w-4 h-4" /> Call 139
            </button>
          </div>
        </div>

        {/* National Emergency 112 */}
        <div className="p-6 rounded-2xl bg-gradient-to-br from-red-950/70 to-gray-900/90 border border-red-600/50 shadow-xl flex flex-col justify-between space-y-4">
          <div>
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-red-400 uppercase tracking-wider">National Police & Emergency</span>
              <span className="px-2 py-0.5 rounded text-[10px] bg-red-500/20 text-red-300 font-bold">ERSS Pan-India</span>
            </div>
            <h2 className="text-xl font-bold text-slate-900 mt-1">National Emergency Response (Police / RPF)</h2>
            <p className="text-xs text-gray-400 mt-1.5">
              Immediate police dispatch, violent threat, physical assault, theft or immediate danger.
            </p>
          </div>
          <div className="flex items-center justify-between pt-2 border-t border-slate-200">
            <span className="font-mono text-3xl font-black text-red-400">112</span>
            <button
              onClick={() => handleInitiateCall("National Emergency (Police)", "112")}
              className="px-6 py-3 rounded-xl bg-red-600 hover:bg-red-500 text-slate-900 font-bold text-sm transition-all flex items-center gap-2 shadow-lg shadow-red-600/30"
            >
              <PhoneCall className="w-4 h-4" /> Call 112
            </button>
          </div>
        </div>
      </div>

      {/* Special Assistance Workflows */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Seat / Berth Dispute */}
        <div
          onClick={onOpenSeatDispute}
          className="p-5 rounded-xl bg-slate-50/80 border border-amber-600/40 hover:border-amber-500 transition-all cursor-pointer space-y-3"
        >
          <div className="flex items-center justify-between">
            <span className="p-2.5 rounded-lg bg-amber-500/10 text-amber-400">
              <UserX className="w-5 h-5" />
            </span>
            <span className="text-xs font-bold text-amber-400">Resolve Safely</span>
          </div>
          <div>
            <h3 className="font-bold text-slate-900 text-base">{t.seatDisputeTitle}</h3>
            <p className="text-xs text-gray-400 mt-1">
              Someone on your reserved berth or refusing to vacate. Step-by-step TTE & RailMadad roadmap.
            </p>
          </div>
          <div className="text-xs text-amber-300 font-semibold flex items-center gap-1">
            <span>Open Dispute Workflow</span> →
          </div>
        </div>

        {/* Women's Safety */}
        <div
          onClick={() => handleInitiateCall("Women's Helpline", "181")}
          className="p-5 rounded-xl bg-slate-50/80 border border-purple-600/40 hover:border-purple-500 transition-all cursor-pointer space-y-3"
        >
          <div className="flex items-center justify-between">
            <span className="p-2.5 rounded-lg bg-purple-500/10 text-purple-400">
              <Shield className="w-5 h-5" />
            </span>
            <span className="text-xs font-bold text-purple-400">Helpline: 181 / 1091</span>
          </div>
          <div>
            <h3 className="font-bold text-slate-900 text-base">Women's Passenger Safety</h3>
            <p className="text-xs text-gray-400 mt-1">
              Dedicated women's assistance, harassment protection, and onboard female RPF escort inquiry.
            </p>
          </div>
          <div className="text-xs text-purple-300 font-semibold flex items-center gap-1">
            <span>Call Helpline 181</span> →
          </div>
        </div>

        {/* Ambulance & Medical */}
        <div
          onClick={() => handleInitiateCall("National Ambulance", "102")}
          className="p-5 rounded-xl bg-slate-50/80 border border-emerald-600/40 hover:border-emerald-500 transition-all cursor-pointer space-y-3"
        >
          <div className="flex items-center justify-between">
            <span className="p-2.5 rounded-lg bg-emerald-500/10 text-emerald-400">
              <HeartPulse className="w-5 h-5" />
            </span>
            <span className="text-xs font-bold text-emerald-400">Helpline: 102</span>
          </div>
          <div>
            <h3 className="font-bold text-slate-900 text-base">Medical & Ambulance Assistance</h3>
            <p className="text-xs text-gray-400 mt-1">
              Emergency medical attention at upcoming junction halt. First-aid box with train guard.
            </p>
          </div>
          <div className="text-xs text-emerald-300 font-semibold flex items-center gap-1">
            <span>Call Ambulance 102</span> →
          </div>
        </div>
      </div>

      {/* Additional Verified Emergency Contacts Directory */}
      <div className="p-6 rounded-2xl bg-slate-50/60 border border-slate-200 space-y-4">
        <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <Shield className="w-4 h-4 text-blue-400" /> Verified National Helplines Directory
        </h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
          <div
            onClick={() => handleInitiateCall("Fire Emergency", "101")}
            className="p-3.5 rounded-xl bg-gray-800/60 border border-gray-700/60 hover:border-gray-600 transition-all cursor-pointer flex items-center justify-between"
          >
            <div>
              <p className="font-bold text-slate-900">Fire Emergency</p>
              <p className="text-gray-400 text-[11px]">National Service</p>
            </div>
            <span className="font-mono font-bold text-lg text-amber-400">101</span>
          </div>

          <div
            onClick={() => handleInitiateCall("Childline Emergency", "1098")}
            className="p-3.5 rounded-xl bg-gray-800/60 border border-gray-700/60 hover:border-gray-600 transition-all cursor-pointer flex items-center justify-between"
          >
            <div>
              <p className="font-bold text-slate-900">Child Safety (Childline)</p>
              <p className="text-gray-400 text-[11px]">Ministry of WCD</p>
            </div>
            <span className="font-mono font-bold text-lg text-cyan-400">1098</span>
          </div>

          <div
            onClick={() => handleInitiateCall("Women Police", "1091")}
            className="p-3.5 rounded-xl bg-gray-800/60 border border-gray-700/60 hover:border-gray-600 transition-all cursor-pointer flex items-center justify-between"
          >
            <div>
              <p className="font-bold text-slate-900">Women's Police Helpline</p>
              <p className="text-gray-400 text-[11px]">State Police / RPF</p>
            </div>
            <span className="font-mono font-bold text-lg text-purple-400">1091</span>
          </div>

          <a
            href="https://railmadad.indianrailways.gov.in"
            target="_blank"
            rel="noopener noreferrer"
            className="p-3.5 rounded-xl bg-blue-950/40 border border-blue-800/50 hover:border-blue-700 transition-all flex items-center justify-between text-blue-300"
          >
            <div>
              <p className="font-bold text-slate-900">RailMadad Portal</p>
              <p className="text-blue-300/80 text-[11px]">Official Web Complaints</p>
            </div>
            <ExternalLink className="w-4 h-4 text-blue-400" />
          </a>
        </div>
      </div>

      {/* Accidental Call Confirmation Dialog */}
      {pendingCall && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-4">
          <div className="bg-slate-50 border border-red-700/60 rounded-2xl max-w-md w-full p-6 space-y-4 shadow-2xl">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
                <AlertTriangle className="w-5 h-5 text-red-400" /> {t.callConfirmTitle}
              </h3>
              <button
                onClick={() => setPendingCall(null)}
                className="text-gray-400 hover:text-slate-900"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-4 rounded-xl bg-red-950/30 border border-red-800/40 space-y-2">
              <p className="text-xs text-gray-300">{t.callConfirmDesc}</p>
              <div className="flex items-center justify-between pt-1">
                <span className="font-bold text-slate-900 text-sm">{pendingCall.serviceName}</span>
                <span className="font-mono text-2xl font-black text-red-400">{pendingCall.number}</span>
              </div>
            </div>

            <p className="text-[11px] text-gray-400">
              This will launch your phone's telephone dialer. Accidental or non-emergency calls to government emergency services may be subject to legal penalties.
            </p>

            <div className="flex gap-3 pt-2">
              <button
                onClick={() => setPendingCall(null)}
                className="flex-1 py-2.5 rounded-xl bg-gray-800 hover:bg-gray-700 text-gray-300 text-xs font-semibold"
              >
                {t.cancel}
              </button>
              <button
                onClick={handleConfirmCall}
                className="flex-1 py-2.5 rounded-xl bg-red-600 hover:bg-red-500 text-slate-900 text-xs font-bold flex items-center justify-center gap-2 shadow-lg shadow-red-600/30"
              >
                <PhoneCall className="w-4 h-4" /> {t.confirmCall}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
