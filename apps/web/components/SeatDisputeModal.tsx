"use client";

import React, { useState } from "react";
import {
  UserX,
  AlertTriangle,
  Shield,
  PhoneCall,
  CheckCircle2,
  X,
  Loader2,
  ExternalLink,
} from "lucide-react";

interface SeatDisputeModalProps {
  isOpen: boolean;
  onClose: () => void;
  trainNumber?: string;
  coach?: string;
  berth?: string;
}

interface DisputeRoadmap {
  reference_id: string;
  safety_directive: string;
  immediate_actions: string[];
  railmadad_helpline: string;
  security_emergency: string;
  tte_assistance_advice: string;
}

export function SeatDisputeModal({
  isOpen,
  onClose,
  trainNumber = "12951",
  coach = "B4",
  berth = "34",
}: SeatDisputeModalProps) {
  const [disputeType, setDisputeType] = useState("OCCUPIED_RESERVED_BERTH");
  const [description, setDescription] = useState("Passenger refuses to vacate assigned reserved berth.");
  const [pnr, setPnr] = useState("2458910243");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [roadmap, setRoadmap] = useState<DisputeRoadmap | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);

    try {
      const res = await fetch("http://localhost:8000/api/v1/assistance/seat-dispute", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          train_number: trainNumber,
          journey_date: "2026-12-01",
          coach,
          berth,
          dispute_type: disputeType,
          pnr: pnr || undefined,
          description,
        }),
      });

      if (!res.ok) {
        throw new Error("Failed to submit dispute");
      }
      const data = await res.json();
      setRoadmap(data);
    } catch {
      // Fallback roadmap for offline/disconnected operation
      setRoadmap({
        reference_id: `DISP-LOCAL-${Date.now().toString().slice(-6)}`,
        safety_directive:
          "CRITICAL SAFETY DIRECTIVE: Do not physically confront or argue with the passenger. Let authorized railway staff handle seat disputes.",
        immediate_actions: [
          `Verify your allocated coach (${coach}) and berth (${berth}) against your ticket.`,
          "Locate the Travelling Ticket Examiner (TTE) in your coach or adjacent coaches.",
          "Dial RailMadad at 139 for immediate onboard staff intervention.",
          "Submit an official complaint on the RailMadad Portal with your PNR.",
        ],
        railmadad_helpline: "139",
        security_emergency: "112",
        tte_assistance_advice:
          `Present your confirmed ticket for Coach ${coach}, Berth ${berth} to the TTE. TTEs carry the authority to inspect identity and re-allot accommodation.`,
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-4">
      <div className="bg-slate-50 border border-amber-600/50 rounded-2xl max-w-lg w-full p-6 space-y-5 shadow-2xl overflow-y-auto max-h-[90vh]">
        <div className="flex items-center justify-between border-b border-slate-200 pb-3">
          <div className="flex items-center gap-2">
            <UserX className="w-5 h-5 text-amber-400" />
            <h3 className="text-lg font-bold text-slate-900">Unauthorized Seat / Berth Dispute</h3>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-slate-900">
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Critical Safety Notice */}
        <div className="p-4 rounded-xl bg-amber-950/40 border border-amber-700/50 text-xs text-amber-200 flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
          <div>
            <p className="font-bold text-amber-300">PASSENGER SAFETY DIRECTIVE:</p>
            <p className="mt-0.5">
              Never physically confront, threaten, or argue with any individual. Railway rules designate the TTE and RPF as the sole authorities to enforce seat allocations.
            </p>
          </div>
        </div>

        {!roadmap ? (
          <form onSubmit={handleSubmit} className="space-y-4 text-xs">
            <div>
              <label className="block text-gray-300 font-semibold mb-1">Select Dispute Category</label>
              <select
                value={disputeType}
                onChange={(e) => setDisputeType(e.target.value)}
                className="w-full p-2.5 rounded-lg bg-gray-950 border border-gray-700 text-slate-900 focus:outline-none focus:border-amber-500"
              >
                <option value="OCCUPIED_RESERVED_BERTH">My reserved seat/berth is occupied by someone else</option>
                <option value="REFUSAL_TO_VACATE">Person refuses to vacate my assigned berth</option>
                <option value="UNAUTHORIZED_COACH_OCCUPANT">Unauthorized passengers crowding the reserved coach</option>
                <option value="PASSENGER_THREAT_OR_HARASSMENT">Facing intimidation, threats, or harassment</option>
                <option value="OTHER_COACH_DISPUTE">Other coach or berth dispute</option>
              </select>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-gray-400 font-medium mb-1">Coach Number</label>
                <input
                  type="text"
                  value={coach}
                  readOnly
                  className="w-full p-2.5 rounded-lg bg-gray-800 border border-gray-700 text-slate-900 font-mono"
                />
              </div>
              <div>
                <label className="block text-gray-400 font-medium mb-1">Berth / Seat</label>
                <input
                  type="text"
                  value={berth}
                  readOnly
                  className="w-full p-2.5 rounded-lg bg-gray-800 border border-gray-700 text-slate-900 font-mono"
                />
              </div>
            </div>

            <div>
              <label className="block text-gray-400 font-medium mb-1">10-Digit PNR Reference</label>
              <input
                type="text"
                value={pnr}
                onChange={(e) => setPnr(e.target.value)}
                placeholder="Optional 10-digit PNR"
                className="w-full p-2.5 rounded-lg bg-gray-950 border border-gray-700 text-slate-900 font-mono"
              />
            </div>

            <div>
              <label className="block text-gray-400 font-medium mb-1">Describe Situation</label>
              <textarea
                rows={2}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="w-full p-2.5 rounded-lg bg-gray-950 border border-gray-700 text-slate-900"
              />
            </div>

            <div className="flex gap-2 pt-2">
              <button
                type="button"
                onClick={onClose}
                className="flex-1 py-2.5 rounded-xl bg-gray-800 hover:bg-gray-700 text-gray-300 font-semibold"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={isSubmitting}
                className="flex-1 py-2.5 rounded-xl bg-amber-600 hover:bg-amber-500 text-slate-900 font-bold flex items-center justify-center gap-2 shadow-lg shadow-amber-600/30"
              >
                {isSubmitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Shield className="w-4 h-4" />}
                Generate Official Roadmap
              </button>
            </div>
          </form>
        ) : (
          <div className="space-y-4 text-xs">
            <div className="p-3 rounded-lg bg-emerald-950/40 border border-emerald-800/40 text-emerald-300 flex items-center justify-between">
              <span className="font-semibold">Case Reference:</span>
              <span className="font-mono font-bold text-slate-900">{roadmap.reference_id}</span>
            </div>

            <div className="space-y-2">
              <p className="font-bold text-slate-900 uppercase tracking-wider text-[11px]">Recommended Action Sequence:</p>
              {roadmap.immediate_actions.map((act, i) => (
                <div key={i} className="p-3 rounded-xl bg-gray-800/60 border border-gray-700/60 text-gray-200 flex items-start gap-2">
                  <span className="w-5 h-5 rounded-full bg-blue-600/30 text-blue-400 flex items-center justify-center font-bold text-[10px] shrink-0 mt-0.5">
                    {i + 1}
                  </span>
                  <span>{act}</span>
                </div>
              ))}
            </div>

            <div className="p-4 rounded-xl bg-[#0f172a] border border-blue-900/40 space-y-2">
              <p className="font-bold text-blue-300">TTE Advice:</p>
              <p className="text-gray-300">{roadmap.tte_assistance_advice}</p>
            </div>

            <div className="flex gap-3 pt-2">
              <a
                href="tel:139"
                className="flex-1 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-slate-900 font-bold flex items-center justify-center gap-2 shadow-lg shadow-blue-600/30"
              >
                <PhoneCall className="w-4 h-4" /> Call RailMadad 139
              </a>
              <button
                onClick={onClose}
                className="px-5 py-2.5 rounded-xl bg-gray-800 hover:bg-gray-700 text-gray-300 font-semibold"
              >
                Close
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
