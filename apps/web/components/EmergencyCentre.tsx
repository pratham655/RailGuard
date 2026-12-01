"use client";

import React, { useState } from "react";
import {
  PhoneCall,
  ShieldAlert,
  AlertTriangle,
  HeartPulse,
  UserX,
  ExternalLink,
  Shield,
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
  trainNumber,
  coach,
  berth,
}: EmergencyCentreProps) {
  const t = TRANSLATIONS[currentLanguage] || TRANSLATIONS.en;
  const [pendingCall, setPendingCall] = useState<PendingCall | null>(null);

  const handleInitiateCall = (serviceName: string, number: string) => {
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
      {/* Crisp Light-Theme Safety Header Banner */}
      <div className="p-6 sm:p-8 rounded-3xl bg-gradient-to-br from-rose-50 via-white to-orange-50/70 border border-rose-200 shadow-sm">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div>
            <div className="flex items-center gap-2 text-xs font-bold text-rose-600 uppercase tracking-widest mb-1.5">
              <ShieldAlert className="w-4 h-4 animate-pulse" />
              <span>PASSENGER SAFETY & EMERGENCY MODE</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight">
              {t.emergencyModeTitle}
            </h1>
            <p className="text-xs sm:text-sm text-slate-600 mt-1 max-w-2xl">
              {t.emergencyModeSubtitle}
            </p>
          </div>

          <div className="p-4 rounded-2xl bg-white border border-rose-200 shadow-2xs text-xs text-slate-700 space-y-1 shrink-0">
            <p className="text-rose-600 font-bold uppercase tracking-wider text-[11px]">Guest & Passenger Access</p>
            {trainNumber ? (
              <p className="text-slate-900 font-bold">
                Train {trainNumber} {coach ? `• Coach ${coach}` : ""} {berth ? `• Berth ${berth}` : ""}
              </p>
            ) : (
              <p className="text-slate-900 font-semibold">All verified national helplines available without sign-in</p>
            )}
            <p className="text-slate-500 text-[11px]">Calls require explicit user confirmation before dialing</p>
          </div>
        </div>
      </div>

      {/* Two Primary Emergency Lifelines */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        {/* RailMadad 139 */}
        <div className="p-6 rounded-2xl bg-white border border-sky-200 shadow-sm flex flex-col justify-between space-y-4">
          <div>
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-sky-700 uppercase tracking-wider">Indian Railways Official</span>
              <span className="px-2.5 py-0.5 rounded-full text-[10px] bg-sky-50 border border-sky-200 text-sky-700 font-bold">
                24x7 Verified
              </span>
            </div>
            <h2 className="text-xl font-bold text-slate-900 mt-1.5">Railway Security & Assistance (RailMadad)</h2>
            <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">
              Onboard security escort, medical emergency on train, cleanliness, catering & seat disputes.
            </p>
          </div>
          <div className="flex items-center justify-between pt-3 border-t border-slate-100">
            <span className="font-mono text-3xl font-black text-sky-600">139</span>
            <button
              onClick={() => handleInitiateCall("Indian Railways (RailMadad)", "139")}
              className="px-5 py-2.5 rounded-xl bg-sky-600 hover:bg-sky-700 text-white font-bold text-sm transition-all flex items-center gap-2 shadow-sm"
            >
              <PhoneCall className="w-4 h-4" /> Call 139
            </button>
          </div>
        </div>

        {/* National Emergency 112 */}
        <div className="p-6 rounded-2xl bg-white border border-rose-200 shadow-sm flex flex-col justify-between space-y-4">
          <div>
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-rose-700 uppercase tracking-wider">National Police & Emergency</span>
              <span className="px-2.5 py-0.5 rounded-full text-[10px] bg-rose-50 border border-rose-200 text-rose-700 font-bold">
                ERSS Pan-India
              </span>
            </div>
            <h2 className="text-xl font-bold text-slate-900 mt-1.5">National Emergency Response (Police / RPF)</h2>
            <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">
              Immediate police dispatch, physical assault, theft, or urgent threat situations.
            </p>
          </div>
          <div className="flex items-center justify-between pt-3 border-t border-slate-100">
            <span className="font-mono text-3xl font-black text-rose-600">112</span>
            <button
              onClick={() => handleInitiateCall("National Emergency (Police)", "112")}
              className="px-5 py-2.5 rounded-xl bg-rose-600 hover:bg-rose-700 text-white font-bold text-sm transition-all flex items-center gap-2 shadow-sm"
            >
              <PhoneCall className="w-4 h-4" /> Call 112
            </button>
          </div>
        </div>
      </div>

      {/* Special Assistance Workflows */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div
          onClick={onOpenSeatDispute}
          className="p-5 rounded-2xl bg-white border border-amber-200 hover:border-amber-400 hover:shadow-md transition-all cursor-pointer space-y-3"
        >
          <div className="flex items-center justify-between">
            <span className="p-2.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-600">
              <UserX className="w-5 h-5" />
            </span>
            <span className="text-xs font-bold text-amber-700">Resolve Safely</span>
          </div>
          <div>
            <h3 className="font-bold text-slate-900 text-base">{t.seatDisputeTitle}</h3>
            <p className="text-xs text-slate-600 mt-1">
              Step-by-step non-confrontational TTE & RailMadad escalation guidance.
            </p>
          </div>
          <div className="text-xs text-amber-700 font-semibold flex items-center gap-1">
            <span>Open Dispute Workflow</span> →
          </div>
        </div>

        <div
          onClick={() => handleInitiateCall("Women's Helpline", "181")}
          className="p-5 rounded-2xl bg-white border border-purple-200 hover:border-purple-400 hover:shadow-md transition-all cursor-pointer space-y-3"
        >
          <div className="flex items-center justify-between">
            <span className="p-2.5 rounded-xl bg-purple-50 border border-purple-200 text-purple-600">
              <Shield className="w-5 h-5" />
            </span>
            <span className="text-xs font-bold text-purple-700">Helpline: 181 / 1091</span>
          </div>
          <div>
            <h3 className="font-bold text-slate-900 text-base">Women&apos;s Passenger Safety</h3>
            <p className="text-xs text-slate-600 mt-1">
              Dedicated women&apos;s assistance, harassment protection, and onboard RPF escort support.
            </p>
          </div>
          <div className="text-xs text-purple-700 font-semibold flex items-center gap-1">
            <span>Call Helpline 181</span> →
          </div>
        </div>

        <div
          onClick={() => handleInitiateCall("National Ambulance", "102")}
          className="p-5 rounded-2xl bg-white border border-emerald-200 hover:border-emerald-400 hover:shadow-md transition-all cursor-pointer space-y-3"
        >
          <div className="flex items-center justify-between">
            <span className="p-2.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-600">
              <HeartPulse className="w-5 h-5" />
            </span>
            <span className="text-xs font-bold text-emerald-700">Helpline: 102</span>
          </div>
          <div>
            <h3 className="font-bold text-slate-900 text-base">Medical & Ambulance Assistance</h3>
            <p className="text-xs text-slate-600 mt-1">
              Emergency medical attention at upcoming halt stations and onboard first-aid assistance.
            </p>
          </div>
          <div className="text-xs text-emerald-700 font-semibold flex items-center gap-1">
            <span>Call Ambulance 102</span> →
          </div>
        </div>
      </div>

      {/* Additional Verified National Contacts Directory */}
      <div className="p-6 rounded-2xl bg-white border border-slate-200 shadow-xs space-y-4">
        <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <Shield className="w-4 h-4 text-sky-600" /> Verified National Helplines Directory
        </h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
          <div
            onClick={() => handleInitiateCall("Fire Emergency", "101")}
            className="p-4 rounded-xl bg-slate-50 border border-slate-200 hover:border-amber-300 transition-all cursor-pointer flex items-center justify-between"
          >
            <div>
              <p className="font-bold text-slate-900">Fire Emergency</p>
              <p className="text-slate-500 text-[11px]">National Service</p>
            </div>
            <span className="font-mono font-bold text-lg text-amber-600">101</span>
          </div>

          <div
            onClick={() => handleInitiateCall("Childline Emergency", "1098")}
            className="p-4 rounded-xl bg-slate-50 border border-slate-200 hover:border-sky-300 transition-all cursor-pointer flex items-center justify-between"
          >
            <div>
              <p className="font-bold text-slate-900">Child Safety (Childline)</p>
              <p className="text-slate-500 text-[11px]">Ministry of WCD</p>
            </div>
            <span className="font-mono font-bold text-lg text-sky-600">1098</span>
          </div>

          <div
            onClick={() => handleInitiateCall("Women Police", "1091")}
            className="p-4 rounded-xl bg-slate-50 border border-slate-200 hover:border-purple-300 transition-all cursor-pointer flex items-center justify-between"
          >
            <div>
              <p className="font-bold text-slate-900">Women&apos;s Police Helpline</p>
              <p className="text-slate-500 text-[11px]">State Police / RPF</p>
            </div>
            <span className="font-mono font-bold text-lg text-purple-600">1091</span>
          </div>

          <a
            href="https://railmadad.indianrailways.gov.in"
            target="_blank"
            rel="noopener noreferrer"
            className="p-4 rounded-xl bg-sky-50 border border-sky-200 hover:border-sky-400 transition-all flex items-center justify-between text-sky-800"
          >
            <div>
              <p className="font-bold text-slate-900">RailMadad Portal</p>
              <p className="text-sky-700 text-[11px]">Official Web Complaints</p>
            </div>
            <ExternalLink className="w-4 h-4 text-sky-600" />
          </a>
        </div>
      </div>

      {/* Accidental Call Confirmation Dialog */}
      {pendingCall && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white border border-rose-200 rounded-2xl max-w-md w-full p-6 space-y-4 shadow-2xl">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
                <AlertTriangle className="w-5 h-5 text-rose-600" /> {t.callConfirmTitle}
              </h3>
              <button onClick={() => setPendingCall(null)} className="text-slate-400 hover:text-slate-700">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 space-y-2">
              <p className="text-xs text-slate-700">{t.callConfirmDesc}</p>
              <div className="flex items-center justify-between pt-1">
                <span className="font-bold text-slate-900 text-sm">{pendingCall.serviceName}</span>
                <span className="font-mono text-2xl font-black text-rose-600">{pendingCall.number}</span>
              </div>
            </div>

            <p className="text-[11px] text-slate-500">
              This launches your device telephone dialer. RailGuard never places silent or automatic emergency calls without confirmation.
            </p>

            <div className="flex gap-3 pt-2">
              <button
                onClick={() => setPendingCall(null)}
                className="flex-1 py-2.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold"
              >
                {t.cancel}
              </button>
              <button
                onClick={handleConfirmCall}
                className="flex-1 py-2.5 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-bold flex items-center justify-center gap-2 shadow-sm"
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
