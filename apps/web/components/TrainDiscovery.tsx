"use client";

import React, { useState } from "react";
import {
  Search,
  Train as TrainIcon,
  MapPin,
  Calendar,
  Clock,
  ArrowRight,
  Shield,
  AlertCircle,
  CheckCircle2,
  Loader2,
  Sparkles,
} from "lucide-react";
import {
  Train,
  TrainRoute,
  searchTrains,
  getTrainRoute,
  createJourney,
  JourneyResponse,
} from "@/lib/api";

interface TrainDiscoveryProps {
  onJourneyCreated?: (journey: JourneyResponse) => void;
}

export function TrainDiscovery({ onJourneyCreated }: TrainDiscoveryProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [isSearching, setIsSearching] = useState(false);
  const [trainResults, setTrainResults] = useState<Train[]>([]);
  const [selectedTrain, setSelectedTrain] = useState<Train | null>(null);
  const [route, setRoute] = useState<TrainRoute | null>(null);
  const [isLoadingRoute, setIsLoadingRoute] = useState(false);

  // Form state
  const [boardingStation, setBoardingStation] = useState("");
  const [destinationStation, setDestinationStation] = useState("");
  const [journeyDate, setJourneyDate] = useState("2026-12-01");
  const [coach, setCoach] = useState("");
  const [berth, setBerth] = useState("");
  const [pnr, setPnr] = useState("");

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const handleSearch = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!searchQuery.trim()) return;

    setIsSearching(true);
    setErrorMessage(null);
    try {
      const results = await searchTrains(searchQuery.trim());
      setTrainResults(results);
      if (results.length === 0) {
        setErrorMessage(`No trains found matching "${searchQuery}". Try searching by train number (e.g. 20901, 12951, 12004), name ("Vande Bharat", "Rajdhani"), or station ("NDLS", "MMCT").`);
      }
    } catch (err: any) {
      setErrorMessage(err.message || "Failed to query train directory. Ensure backend service is running.");
    } finally {
      setIsSearching(false);
    }
  };

  const handleSelectTrain = async (train: Train) => {
    setSelectedTrain(train);
    setIsLoadingRoute(true);
    setErrorMessage(null);
    setRoute(null);
    setBoardingStation("");
    setDestinationStation("");

    try {
      const loadedRoute = await getTrainRoute(train.train_number);
      setRoute(loadedRoute);
      if (loadedRoute.halts.length > 0) {
        setBoardingStation(loadedRoute.halts[0].station_code);
        setDestinationStation(loadedRoute.halts[loadedRoute.halts.length - 1].station_code);
      }
    } catch (err: any) {
      setErrorMessage(err.message || "Failed to load route timetable.");
    } finally {
      setIsLoadingRoute(false);
    }
  };

  const handleCreateJourney = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedTrain) return;

    if (!boardingStation || !destinationStation) {
      setErrorMessage("Please select both boarding and destination stations.");
      return;
    }

    if (boardingStation === destinationStation) {
      setErrorMessage("Boarding and destination stations cannot be identical.");
      return;
    }

    setIsSubmitting(true);
    setErrorMessage(null);

    try {
      const created = await createJourney({
        train_number: selectedTrain.train_number,
        boarding_station_code: boardingStation,
        destination_station_code: destinationStation,
        journey_date: journeyDate,
        coach: coach.trim() || undefined,
        berth: berth.trim() || undefined,
        pnr: pnr.trim() || undefined,
      });

      setSuccessMessage(`Journey for train ${created.train_number} initialized successfully!`);
      if (onJourneyCreated) {
        setTimeout(() => {
          onJourneyCreated(created);
        }, 800);
      }
    } catch (err: any) {
      setErrorMessage(err.message || "Failed to register journey.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Search Header */}
      <div className="p-6 rounded-2xl bg-gradient-to-br from-[#10172a] to-[#0c1220] border border-blue-900/30 shadow-xl">
        <div className="max-w-2xl">
          <div className="flex items-center gap-2 text-xs font-semibold text-blue-400 uppercase tracking-wider mb-2">
            <Search className="w-4 h-4" />
            <span>Train Discovery & Journey Engine</span>
          </div>
          <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
            Find Your Train & Arm Destination Guardian
          </h2>
          <p className="text-sm text-gray-400 mt-1">
            Search authorized schedules by train number (e.g. 12951), train name, or major terminal station.
          </p>

          <form onSubmit={handleSearch} className="mt-5 flex gap-2">
            <div className="relative flex-1">
              <Search className="w-5 h-5 absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400" />
              <input
                type="text"
                placeholder="Enter train number or name (e.g., 12951, Rajdhani)..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-11 pr-4 py-3 rounded-xl bg-slate-50/90 border border-gray-700 text-slate-900 placeholder-gray-500 focus:outline-none focus:border-blue-500 text-sm transition-all"
              />
            </div>
            <button
              type="submit"
              disabled={isSearching}
              className="px-6 py-3 rounded-xl bg-blue-600 hover:bg-blue-500 text-slate-900 font-semibold text-sm transition-all flex items-center gap-2 disabled:opacity-50 shrink-0 shadow-lg shadow-blue-600/20"
            >
              {isSearching ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
              Search
            </button>
          </form>

          {/* Quick suggestions */}
          <div className="mt-3 flex items-center gap-2 text-xs text-gray-400 flex-wrap">
            <span>Suggestions:</span>
            {["12951", "12004", "22691"].map((code) => (
              <button
                key={code}
                onClick={() => {
                  setSearchQuery(code);
                  searchTrains(code).then(setTrainResults).catch(() => {});
                }}
                className="px-2 py-0.5 rounded bg-gray-800 hover:bg-gray-700 text-gray-300 font-mono text-[11px] border border-gray-700"
              >
                {code}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Error & Success Alerts */}
      {errorMessage && (
        <div className="p-4 rounded-xl bg-red-950/40 border border-red-800/40 text-red-300 flex items-center gap-3 text-sm">
          <AlertCircle className="w-5 h-5 shrink-0 text-red-400" />
          <span>{errorMessage}</span>
        </div>
      )}

      {successMessage && (
        <div className="p-4 rounded-xl bg-emerald-950/40 border border-emerald-800/40 text-emerald-300 flex items-center gap-3 text-sm">
          <CheckCircle2 className="w-5 h-5 shrink-0 text-emerald-400" />
          <span>{successMessage}</span>
        </div>
      )}

      {/* Search Results */}
      {trainResults.length > 0 && (
        <div className="space-y-4">
          <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <TrainIcon className="w-4 h-4 text-blue-400" /> Available Trains ({trainResults.length})
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {trainResults.map((t) => (
              <div
                key={t.train_number}
                onClick={() => handleSelectTrain(t)}
                className={`p-5 rounded-xl border cursor-pointer transition-all ${
                  selectedTrain?.train_number === t.train_number
                    ? "bg-[#131d36] border-blue-500 shadow-lg shadow-blue-500/10"
                    : "bg-slate-50/60 border-slate-200 hover:border-gray-700 hover:bg-slate-50/90"
                }`}
              >
                <div className="flex items-center justify-between mb-2">
                  <span className="font-mono font-bold text-lg text-blue-400">{t.train_number}</span>
                  {t.provenance.environment === "sandbox" && (
                    <span className="px-2 py-0.5 rounded text-[10px] uppercase font-bold tracking-wider bg-amber-500/10 text-amber-400 border border-amber-500/20">
                      DEMO / SANDBOX
                    </span>
                  )}
                </div>
                <h4 className="font-bold text-slate-900 text-sm line-clamp-1">{t.train_name}</h4>
                <div className="mt-3 flex items-center justify-between text-xs text-gray-400">
                  <span>{t.origin_station_code} → {t.destination_station_code}</span>
                  <span className="text-gray-300 font-medium">{t.train_type}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Selected Train Route & Journey Planning Form */}
      {selectedTrain && (
        <div className="p-6 rounded-2xl bg-slate-50/70 border border-slate-200 space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-5 border-b border-slate-200">
            <div>
              <div className="flex items-center gap-2">
                <span className="font-mono font-bold text-xl text-blue-400">{selectedTrain.train_number}</span>
                <span className="text-xl font-bold text-slate-900">• {selectedTrain.train_name}</span>
              </div>
              <p className="text-xs text-gray-400 mt-1">
                Route Distance: {selectedTrain.total_distance_km} km | Operating Days: {selectedTrain.operating_days.join(", ")}
              </p>
            </div>
            {selectedTrain.provenance.environment === "sandbox" && (
              <div className="flex items-center gap-2 text-xs text-amber-400 bg-amber-950/40 border border-amber-800/40 px-3 py-1.5 rounded-lg w-fit">
                <Shield className="w-4 h-4 text-amber-400" />
                <span>Deterministic Sandbox Mode Active</span>
              </div>
            )}
          </div>

          {isLoadingRoute ? (
            <div className="py-12 flex flex-col items-center justify-center gap-3 text-gray-400">
              <Loader2 className="w-8 h-8 animate-spin text-blue-400" />
              <p className="text-xs">Loading authorized timetable halts...</p>
            </div>
          ) : route ? (
            <div className="space-y-6">
              {/* Route Halts Timeline */}
              <div>
                <h4 className="text-sm font-bold text-gray-200 mb-3 flex items-center gap-2">
                  <Clock className="w-4 h-4 text-blue-400" /> Route Timetable ({route.halts.length} stations)
                </h4>
                <div className="flex gap-3 overflow-x-auto pb-4 pt-1 scrollbar-thin">
                  {route.halts.map((halt, idx) => (
                    <div
                      key={halt.station_code}
                      className="shrink-0 p-3 rounded-xl bg-gray-800/60 border border-gray-700/60 min-w-[150px] space-y-1.5"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-bold text-sm text-blue-300">{halt.station_code}</span>
                        <span className="text-[10px] text-gray-400">#{idx + 1}</span>
                      </div>
                      <p className="text-xs text-slate-900 font-medium truncate">{halt.station_name}</p>
                      <div className="text-[11px] text-gray-400 pt-1 border-t border-gray-700 flex justify-between">
                        <span>Arr: {halt.scheduled_arrival || "--:--"}</span>
                        <span>Dep: {halt.scheduled_departure || "--:--"}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Passenger Journey Configuration Form */}
              <form onSubmit={handleCreateJourney} className="p-5 rounded-xl bg-[#0e1627] border border-blue-900/30 space-y-4">
                <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                  <Sparkles className="w-4 h-4 text-blue-400" />
                  <span>Configure Journey & Wake-Up Preferences</span>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  {/* Boarding Station */}
                  <div>
                    <label className="block text-xs font-semibold text-gray-300 mb-1">
                      Boarding Station *
                    </label>
                    <select
                      value={boardingStation}
                      onChange={(e) => setBoardingStation(e.target.value)}
                      className="w-full p-2.5 rounded-lg bg-slate-50 border border-gray-700 text-slate-900 text-xs focus:outline-none focus:border-blue-500"
                    >
                      {route.halts.map((h) => (
                        <option key={h.station_code} value={h.station_code}>
                          {h.station_name} ({h.station_code})
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* Destination Station */}
                  <div>
                    <label className="block text-xs font-semibold text-gray-300 mb-1">
                      Destination Station *
                    </label>
                    <select
                      value={destinationStation}
                      onChange={(e) => setDestinationStation(e.target.value)}
                      className="w-full p-2.5 rounded-lg bg-slate-50 border border-gray-700 text-slate-900 text-xs focus:outline-none focus:border-blue-500"
                    >
                      {route.halts.map((h) => (
                        <option key={h.station_code} value={h.station_code}>
                          {h.station_name} ({h.station_code})
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* Date */}
                  <div>
                    <label className="block text-xs font-semibold text-gray-300 mb-1">
                      Journey Date *
                    </label>
                    <input
                      type="date"
                      value={journeyDate}
                      onChange={(e) => setJourneyDate(e.target.value)}
                      className="w-full p-2.5 rounded-lg bg-slate-50 border border-gray-700 text-slate-900 text-xs focus:outline-none focus:border-blue-500"
                    />
                  </div>
                </div>

                {/* Optional Coach & Berth */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div>
                    <label className="block text-xs font-semibold text-gray-400 mb-1">Coach (Optional)</label>
                    <input
                      type="text"
                      placeholder="e.g. B4"
                      value={coach}
                      onChange={(e) => setCoach(e.target.value)}
                      className="w-full p-2.5 rounded-lg bg-slate-50 border border-gray-700 text-slate-900 text-xs focus:outline-none focus:border-blue-500"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-gray-400 mb-1">Berth (Optional)</label>
                    <input
                      type="text"
                      placeholder="e.g. 34 (SL)"
                      value={berth}
                      onChange={(e) => setBerth(e.target.value)}
                      className="w-full p-2.5 rounded-lg bg-slate-50 border border-gray-700 text-slate-900 text-xs focus:outline-none focus:border-blue-500"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-gray-400 mb-1">PNR Number (Optional)</label>
                    <input
                      type="text"
                      placeholder="10-digit PNR"
                      value={pnr}
                      onChange={(e) => setPnr(e.target.value)}
                      className="w-full p-2.5 rounded-lg bg-slate-50 border border-gray-700 text-slate-900 text-xs focus:outline-none focus:border-blue-500"
                    />
                  </div>
                </div>

                <div className="pt-2 flex justify-end">
                  <button
                    type="submit"
                    disabled={isSubmitting}
                    className="px-6 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-slate-900 font-semibold text-xs transition-all flex items-center gap-2 disabled:opacity-50 shadow-lg shadow-blue-600/20"
                  >
                    {isSubmitting ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <Shield className="w-4 h-4 text-blue-200" />
                    )}
                    Arm Destination Guardian & Create Journey
                  </button>
                </div>
              </form>
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}
