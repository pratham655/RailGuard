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
  Info,
  ChevronRight,
  BellRing,
} from "lucide-react";
import {
  Train,
  TrainRoute,
  searchTrains,
  getTrainRoute,
  createJourney,
  JourneyResponse,
} from "@/lib/api";
import { LanguageCode, useTranslation } from "@/lib/i18n";
import { Card } from "./ui/Card";
import { Button } from "./ui/Button";
import { ProvenanceBadge } from "./ui/Badge";

interface TrainDiscoveryProps {
  currentLanguage?: LanguageCode;
  onJourneyCreated?: (journey: JourneyResponse) => void;
}

export function TrainDiscovery({
  currentLanguage = "en",
  onJourneyCreated,
}: TrainDiscoveryProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [isSearching, setIsSearching] = useState(false);
  const [trainResults, setTrainResults] = useState<Train[]>([]);
  const [selectedTrain, setSelectedTrain] = useState<Train | null>(null);
  const [route, setRoute] = useState<TrainRoute | null>(null);
  const [isLoadingRoute, setIsLoadingRoute] = useState(false);

  // Form state
  const [boardingStation, setBoardingStation] = useState("");
  const [destinationStation, setDestinationStation] = useState("");
  const [journeyDate, setJourneyDate] = useState(() => {
    const today = new Date();
    return today.toISOString().split("T")[0];
  });
  const [coach, setCoach] = useState("");
  const [berth, setBerth] = useState("");
  const [pnr, setPnr] = useState("");

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const t = useTranslation(currentLanguage);

  const handleSearch = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!searchQuery.trim()) return;

    setIsSearching(true);
    setErrorMessage(null);
    setSelectedTrain(null);
    setRoute(null);

    try {
      const results = await searchTrains(searchQuery.trim());
      setTrainResults(results);
      if (results.length === 0) {
        setErrorMessage(
          `No trains found matching "${searchQuery}". Try searching by train number (e.g. 20607, 12951, 12004), name ("Vande Bharat", "Rajdhani"), or station ("MAS", "SBC", "NDLS").`
        );
      }
    } catch (err: any) {
      setErrorMessage(
        err.message || "Failed to query train directory. Ensure backend service is running."
      );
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
    if (!selectedTrain || !route) return;

    // Validation 1: Required fields
    if (!boardingStation || !destinationStation) {
      setErrorMessage("Please select both boarding and destination stations.");
      return;
    }

    if (boardingStation === destinationStation) {
      setErrorMessage("Boarding and destination stations cannot be identical.");
      return;
    }

    // Validation 2: Station Ordering - Boarding must precede Destination along the route
    const boardingIndex = route.halts.findIndex((h) => h.station_code === boardingStation);
    const destIndex = route.halts.findIndex((h) => h.station_code === destinationStation);

    if (boardingIndex === -1 || destIndex === -1) {
      setErrorMessage("Selected stations are not valid halts on this train route.");
      return;
    }

    if (boardingIndex >= destIndex) {
      setErrorMessage(
        `Invalid station sequence: Boarding station (${boardingStation}) must precede Destination station (${destinationStation}) along train ${selectedTrain.train_number}'s route.`
      );
      return;
    }

    // Validation 3: Journey Date
    if (!journeyDate) {
      setErrorMessage("Please select a valid journey date.");
      return;
    }

    // Validation 4: Optional PNR format check (10 digits if provided)
    if (pnr.trim() && !/^\d{10}$/.test(pnr.trim())) {
      setErrorMessage("PNR number must be exactly 10 numeric digits.");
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

      setSuccessMessage(
        `Journey for train ${created.train_number} initialized successfully! Journey Guardian is now armed for ${destinationStation}.`
      );
      if (onJourneyCreated) {
        setTimeout(() => {
          onJourneyCreated(created);
        }, 700);
      }
    } catch (err: any) {
      setErrorMessage(err.message || "Failed to register journey.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Search Header Hero Card */}
      <Card variant="accent" className="p-6 sm:p-8">
        <div className="max-w-2xl">
          <div className="flex items-center gap-2 text-xs font-bold text-sky-700 uppercase tracking-wider mb-2">
            <Search className="w-4 h-4 text-sky-600" />
            <span>{t.trainDiscovery}</span>
          </div>
          <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
            Find Your Train & Plan Journey
          </h2>
          <p className="text-xs sm:text-sm text-slate-600 mt-1">
            Search verified schedules by train number (e.g. 20607, 12951), train name, or major railway terminal.
          </p>

          <form onSubmit={handleSearch} className="mt-5 flex flex-col sm:flex-row gap-2">
            <div className="relative flex-1">
              <Search className="w-4 h-4 absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                placeholder={t.searchPlaceholder}
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-white border border-slate-300 text-slate-900 placeholder-slate-400 focus:outline-none focus:border-sky-500 focus:ring-2 focus:ring-sky-100 text-xs sm:text-sm shadow-xs transition-all"
              />
            </div>
            <Button
              type="submit"
              disabled={isSearching}
              variant="primary"
              size="md"
              leftIcon={isSearching ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
            >
              {isSearching ? t.loading : t.search}
            </Button>
          </form>

          {/* Quick suggestions */}
          <div className="mt-3 flex items-center gap-2 text-xs text-slate-500 flex-wrap">
            <span className="font-medium">Popular:</span>
            {["20607", "12951", "12004", "22691"].map((code) => (
              <button
                key={code}
                onClick={() => {
                  setSearchQuery(code);
                  searchTrains(code).then(setTrainResults).catch(() => {});
                }}
                className="px-2 py-0.5 rounded-md bg-white hover:bg-sky-50 text-slate-700 hover:text-sky-700 font-mono text-[11px] font-semibold border border-slate-200 shadow-xs transition-colors"
              >
                {code}
              </button>
            ))}
          </div>
        </div>
      </Card>

      {/* Error & Success Feedback Alerts */}
      {errorMessage && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 flex items-center gap-3 text-xs sm:text-sm animate-in fade-in">
          <AlertCircle className="w-5 h-5 shrink-0 text-rose-600" />
          <span className="font-medium">{errorMessage}</span>
        </div>
      )}

      {successMessage && (
        <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 flex items-center gap-3 text-xs sm:text-sm animate-in fade-in">
          <CheckCircle2 className="w-5 h-5 shrink-0 text-emerald-600" />
          <span className="font-medium">{successMessage}</span>
        </div>
      )}

      {/* Train Search Results Grid */}
      {trainResults.length > 0 && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <TrainIcon className="w-4 h-4 text-sky-600" /> {t.availableTrains} ({trainResults.length})
            </h3>
            <span className="text-xs text-slate-500 font-medium">Click a train card to inspect route & configure</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {trainResults.map((t) => (
              <div
                key={t.train_number}
                onClick={() => handleSelectTrain(t)}
                className={`p-5 rounded-2xl border transition-all cursor-pointer ${
                  selectedTrain?.train_number === t.train_number
                    ? "bg-sky-50/80 border-sky-400 shadow-sm ring-2 ring-sky-200"
                    : "bg-white border-slate-200 hover:border-sky-300 hover:shadow-sm"
                }`}
              >
                <div className="flex items-center justify-between mb-2">
                  <span className="font-mono font-bold text-lg text-sky-700 bg-sky-100/70 px-2.5 py-0.5 rounded-lg border border-sky-200">
                    {t.train_number}
                  </span>
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold tracking-wider uppercase bg-slate-100 text-slate-700 border border-slate-200">
                    {t.train_type}
                  </span>
                </div>

                <h4 className="font-bold text-slate-900 text-sm line-clamp-1">{t.train_name}</h4>

                <div className="mt-3 pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
                  <div className="flex items-center gap-1.5 font-semibold text-slate-800">
                    <span>{t.origin_station_code}</span>
                    <ArrowRight className="w-3 h-3 text-slate-400" />
                    <span>{t.destination_station_code}</span>
                  </div>
                  <span className="text-[11px] text-slate-500">
                    {t.total_distance_km ? `${t.total_distance_km} km` : ""}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Selected Train Route & Journey Creation Experience */}
      {selectedTrain && (
        <Card className="p-6 sm:p-8 space-y-6">
          {/* Selected Train Header Info */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-6 border-b border-slate-200">
            <div>
              <div className="flex flex-wrap items-center gap-2 mb-1.5">
                <span className="font-mono font-bold text-xl text-sky-700 bg-sky-100 px-3 py-0.5 rounded-xl border border-sky-200">
                  {selectedTrain.train_number}
                </span>
                <span className="text-xl font-extrabold text-slate-900">{selectedTrain.train_name}</span>
              </div>
              <p className="text-xs text-slate-500 mt-1">
                Route Distance: <strong>{selectedTrain.total_distance_km} km</strong> | Operating Days:{" "}
                <strong className="text-slate-700">{selectedTrain.operating_days?.join(", ") || "Daily"}</strong>
              </p>
            </div>
            <div className="shrink-0">
              <ProvenanceBadge freshness={selectedTrain.provenance?.freshness as any || "VERIFIED_SCHEDULE"} />
            </div>
          </div>

          {isLoadingRoute ? (
            <div className="py-12 flex flex-col items-center justify-center gap-3 text-slate-400">
              <Loader2 className="w-7 h-7 animate-spin text-sky-600" />
              <p className="text-xs text-slate-500 font-medium">Loading verified timetable halts and sequence...</p>
            </div>
          ) : route ? (
            <div className="space-y-6">
              {/* Route Timetable Halts */}
              <div>
                <h4 className="text-sm font-bold text-slate-900 mb-3 flex items-center gap-2">
                  <Clock className="w-4 h-4 text-sky-600" /> Route Timetable ({route.halts.length} stations)
                </h4>
                <div className="flex gap-3 overflow-x-auto pb-3 pt-1 scrollbar-thin">
                  {route.halts.map((halt, idx) => (
                    <div
                      key={halt.station_code}
                      className="shrink-0 p-3.5 rounded-xl bg-slate-50 border border-slate-200 min-w-[160px] space-y-1.5 shadow-2xs"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-bold text-xs text-sky-700 bg-sky-100 px-1.5 py-0.5 rounded">
                          {halt.station_code}
                        </span>
                        <span className="text-[10px] text-slate-400 font-semibold">#{idx + 1}</span>
                      </div>
                      <p className="text-xs text-slate-900 font-bold truncate">{halt.station_name}</p>
                      <div className="text-[11px] text-slate-600 pt-1.5 border-t border-slate-200 flex justify-between">
                        <span>Arr: {halt.scheduled_arrival || "--:--"}</span>
                        <span>Dep: {halt.scheduled_departure || "--:--"}</span>
                      </div>
                      <div className="text-[10px] text-slate-400 flex justify-between">
                        <span>Halt: {halt.halt_minutes}m</span>
                        <span>{halt.distance_from_origin_km} km</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Passenger Journey Configuration Form */}
              <form onSubmit={handleCreateJourney} className="p-6 rounded-2xl bg-slate-50/80 border border-slate-200 space-y-5">
                <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                  <Sparkles className="w-4 h-4 text-sky-600" />
                  <span>Configure Journey & Wake-Up Preferences</span>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  {/* Boarding Station Dropdown */}
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1.5">
                      {t.sourceStation} *
                    </label>
                    <select
                      value={boardingStation}
                      onChange={(e) => setBoardingStation(e.target.value)}
                      className="w-full p-2.5 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-medium focus:outline-none focus:border-sky-500 focus:ring-2 focus:ring-sky-100 shadow-2xs"
                    >
                      {route.halts.map((h, i) => (
                        <option key={h.station_code} value={h.station_code}>
                          #{i + 1} {h.station_name} ({h.station_code})
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* Destination Station Dropdown */}
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1.5">
                      {t.destStation} *
                    </label>
                    <select
                      value={destinationStation}
                      onChange={(e) => setDestinationStation(e.target.value)}
                      className="w-full p-2.5 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-medium focus:outline-none focus:border-sky-500 focus:ring-2 focus:ring-sky-100 shadow-2xs"
                    >
                      {route.halts.map((h, i) => (
                        <option key={h.station_code} value={h.station_code}>
                          #{i + 1} {h.station_name} ({h.station_code})
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* Date Input */}
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1.5">
                      {t.dateOfJourney} *
                    </label>
                    <input
                      type="date"
                      value={journeyDate}
                      onChange={(e) => setJourneyDate(e.target.value)}
                      className="w-full p-2.5 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs font-medium focus:outline-none focus:border-sky-500 focus:ring-2 focus:ring-sky-100 shadow-2xs"
                    />
                  </div>
                </div>

                {/* Optional Coach, Berth, and PNR inputs */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1.5">
                      Coach (Optional)
                    </label>
                    <input
                      type="text"
                      placeholder="e.g. C1, B4, E1"
                      value={coach}
                      onChange={(e) => setCoach(e.target.value)}
                      className="w-full p-2.5 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs placeholder-slate-400 focus:outline-none focus:border-sky-500 shadow-2xs"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1.5">
                      Berth / Seat (Optional)
                    </label>
                    <input
                      type="text"
                      placeholder="e.g. 34, 18 (Window)"
                      value={berth}
                      onChange={(e) => setBerth(e.target.value)}
                      className="w-full p-2.5 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs placeholder-slate-400 focus:outline-none focus:border-sky-500 shadow-2xs"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1.5">
                      10-Digit PNR (Optional)
                    </label>
                    <input
                      type="text"
                      maxLength={10}
                      placeholder="10-digit Indian Railways PNR"
                      value={pnr}
                      onChange={(e) => setPnr(e.target.value)}
                      className="w-full p-2.5 rounded-xl bg-white border border-slate-300 text-slate-900 text-xs placeholder-slate-400 focus:outline-none focus:border-sky-500 shadow-2xs font-mono"
                    />
                  </div>
                </div>

                <div className="pt-2 flex flex-col sm:flex-row items-center justify-between gap-3 border-t border-slate-200">
                  <div className="flex items-center gap-2 text-xs text-slate-600">
                    <BellRing className="w-4 h-4 text-sky-600 shrink-0" />
                    <span>Journey Guardian will arm dynamic 45m & 15m arrival wake-up alerts.</span>
                  </div>

                  <Button
                    type="submit"
                    disabled={isSubmitting}
                    variant="primary"
                    size="md"
                    isLoading={isSubmitting}
                    leftIcon={<Shield className="w-4 h-4" />}
                  >
                    Arm Destination Guardian & Create Journey
                  </Button>
                </div>
              </form>
            </div>
          ) : null}
        </Card>
      )}
    </div>
  );
}
