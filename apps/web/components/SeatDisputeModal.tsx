"use client";

import React, { useState } from "react";
import {
  UserX,
  AlertTriangle,
  Shield,
  PhoneCall,
  X,
  Loader2,
  ExternalLink,
} from "lucide-react";
import { API_BASE_URL } from "@/lib/api";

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
  trainNumber = "",
  coach = "",
  berth = "",
}: SeatDisputeModalProps) {
  const [disputeType, setDisputeType] = useState("OCCUPIED_RESERVED_BERTH");
  const [description, setDescription] = useState("Passenger refuses to vacate assigned reserved berth.");
  const [coachInput, setCoachInput] = useState(coach);
  const [berthInput, setBerthInput] = useState(berth);
  const [pnr, setPnr] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [roadmap, setRoadmap] = useState<DisputeRoadmap | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);

    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/assistance/seat-dispute`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          train_number: trainNumber || "N/A",
          journey_date: new Date().toISOString().split("T")[0],
          coach: coachInput || "Unassigned",
          berth: berthInput || "Unassigned",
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
      setRoadmap({
        reference_id: `DISP-GUIDE-${Date.now().toString().slice(-6)}`,
        safety_directive:
          "CRITICAL SAFETY DIRECTIVE: Do not physically confront or argue with anyone. Let authorized railway staff handle seat disputes.",
        immediate_actions: [
          "Verify your allocated coach and berth on your confirmed ticket or IRCTC booking.",
          "Locate the Travelling Ticket Examiner (TTE) in your coach or adjacent coaches.",
          "Dial RailMadad at 139 for official onboard railway staff intervention.",
          "Submit an official grievance on railmadad.indianrailways.gov.in with your PNR.",
        ],
        railmadad_helpline: "139",
        security_emergency: "112",
        tte_assistance_advice:
          "Present your confirmed ticket and ID to the TTE, who carries official authority to enforce seat allocations.",
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white border border-slate-200 rounded-2xl max-w-lg w-full p-6 space-y-5 shadow-2xl overflow-y-auto max-h-[90vh]">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2">
            <UserX className="w-5 h-5 text-amber-600" />
            <h3 className="text-lg font-bold text-slate-900">Unauthorized Seat / Berth Dispute</h3>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
          <div>
            <p className="font-bold text-amber-900">PASSENGER SAFETY DIRECTIVE:</p>
            <p className="mt-0.5 leading-relaxed">
              Never physically confront or argue with any individual. Indian Railways designates the TTE and RPF as the official authorities to enforce reservations.
            </p>
          </div>
        </div>

        {!roadmap ? (
          <form onSubmit={handleSubmit} className="space-y-4 text-xs">
            <div>
              <label className="block text-slate-700 font-semibold mb-1">Select Dispute Category</label>
              <select
                value={disputeType}
                onChange={(e) => setDisputeType(e.target.value)}
                className="w-full p-2.5 rounded-xl bg-slate-50 border border-slate-300 text-slate-900 focus:outline-none focus:border-amber-500"
              >
                <option value="OCCUPIED_RESERVED_BERTH">My reserved seat/berth is occupied by someone else</option>
                <option value="REFUSAL_TO_VACATE">Person refuses to vacate my assigned berth</option>
                <option value="UNAUTHORIZED_COACH_OCCUPANT">Unauthorized passengers crowding reserved coach</option>
                <option value="PASSENGER_THREAT_OR_HARASSMENT">Facing intimidation, threats, or harassment</option>
                <option value="OTHER_COACH_DISPUTE">Other coach or berth dispute</option>
              </select>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-slate-600 font-semibold mb-1">Coach Number</label>
                <input
                  type="text"
                  value={coachInput}
                  onChange={(e) => setCoachInput(e.target.value)}
                  placeholder="e.g. B4"
                  className="w-full p-2.5 rounded-xl bg-slate-50 border border-slate-300 text-slate-900 font-mono"
                />
              </div>
              <div>
                <label className="block text-slate-600 font-semibold mb-1">Berth / Seat</label>
                <input
                  type="text"
                  value={berthInput}
                  onChange={(e) => setBerthInput(e.target.value)}
                  placeholder="e.g. 34"
                  className="w-full p-2.5 rounded-xl bg-slate-50 border border-slate-300 text-slate-900 font-mono"
                />
              </div>
            </div>

            <div>
              <label className="block text-slate-600 font-semibold mb-1">10-Digit PNR Reference (Optional)</label>
              <input
                type="text"
                value={pnr}
                onChange={(e) => setPnr(e.target.value)}
                placeholder="Optional 10-digit PNR"
                className="w-full p-2.5 rounded-xl bg-slate-50 border border-slate-300 text-slate-900 font-mono"
              />
            </div>

            <div>
              <label className="block text-slate-600 font-semibold mb-1">Describe Situation</label>
              <textarea
                rows={2}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="w-full p-2.5 rounded-xl bg-slate-50 border border-slate-300 text-slate-900"
              />
            </div>

            <div className="flex gap-2 pt-2">
              <button
                type="button"
                onClick={onClose}
                className="flex-1 py-2.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={isSubmitting}
                className="flex-1 py-2.5 rounded-xl bg-amber-500 hover:bg-amber-600 text-white font-bold flex items-center justify-center gap-2 shadow-sm"
              >
                {isSubmitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Shield className="w-4 h-4" />}
                Generate Official Roadmap
              </button>
            </div>
          </form>
        ) : (
          <div className="space-y-4 text-xs">
            <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 flex items-center justify-between">
              <span className="font-semibold">Guidance Reference:</span>
              <span className="font-mono font-bold text-slate-900">{roadmap.reference_id}</span>
            </div>

            <div className="space-y-2">
              <p className="font-bold text-slate-900">Recommended Non-Confrontational Steps:</p>
              <ul className="space-y-1.5 list-disc pl-4 text-slate-700">
                {roadmap.immediate_actions.map((step, i) => (
                  <li key={i}>{step}</li>
                ))}
              </ul>
            </div>

            <div className="grid grid-cols-2 gap-2.5 pt-2">
              <a
                href={`tel:${roadmap.railmadad_helpline}`}
                className="py-2.5 px-3 rounded-xl bg-sky-600 hover:bg-sky-700 text-white font-bold flex items-center justify-center gap-1.5"
              >
                <PhoneCall className="w-3.5 h-3.5" /> Call 139 RailMadad
              </a>
              <a
                href={`tel:${roadmap.security_emergency}`}
                className="py-2.5 px-3 rounded-xl bg-rose-600 hover:bg-rose-700 text-white font-bold flex items-center justify-center gap-1.5"
              >
                <PhoneCall className="w-3.5 h-3.5" /> Call 112 Police
              </a>
            </div>

            <div className="flex items-center justify-between pt-2 border-t border-slate-100">
              <a
                href="https://railmadad.indianrailways.gov.in"
                target="_blank"
                rel="noopener noreferrer"
                className="text-sky-600 font-semibold hover:underline inline-flex items-center gap-1"
              >
                Open RailMadad Web Portal <ExternalLink className="w-3 h-3" />
              </a>
              <button onClick={() => setRoadmap(null)} className="text-slate-500 hover:text-slate-800 font-medium">
                Done / Close
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
