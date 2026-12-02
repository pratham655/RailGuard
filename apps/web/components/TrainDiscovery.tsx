"use client";

import React, { useState, useEffect } from "react";
import {
  Search,
  Train as TrainIcon,
  Calendar,
  Clock,
  ArrowRight,
  Shield,
  AlertCircle,
  CheckCircle2,
  Loader2,
  Sparkles,
  BellRing,
  SlidersHorizontal,
  Globe2,
} from "lucide-react";
import {
  Train,
  TrainDiscoverItem,
  TrainRoute,
  MediaAttribution,
  CatalogueStatus,
  searchTrains,
  searchTrainsPaginated,
  getLastTrainSearchMeta,
  discoverTrains,
  getTrainRoute,
  getTrainCategoryMedia,
  createJourney,
  JourneyResponse,
} from "@/lib/api";
import { LanguageCode, useTranslation } from "@/lib/i18n";
import { Card } from "./ui/Card";
import { Button } from "./ui/Button";
import { ProvenanceBadge } from "./ui/Badge";
import { MediaImage } from "./ui/MediaImage";
import { PhotographicHero } from "./ui/PhotographicHero";

interface TrainDiscoveryProps {
  currentLanguage?: LanguageCode;
  initialQuery?: string;
  initialFromStation?: string;
  initialToStation?: string;
  onJourneyCreated?: (journey: JourneyResponse) => void;
  onExploreDestination?: (stationCode: string) => void;
  onOpenAuth?: () => void;
  mode?: "discovery" | "planner";
}

const CATEGORY_FILTERS = ["All", "Vande Bharat", "Rajdhani", "Shatabdi", "Duronto", "Garib Rath", "Superfast"];
const DEPARTURE_WINDOWS = [
  { id: "all", label: "Any Time" },
  { id: "morning", label: "Morning (05–12)" },
  { id: "afternoon", label: "Afternoon (12–17)" },
  { id: "evening", label: "Evening (17–21)" },
  { id: "night", label: "Night (21–05)" },
];

type DisplayTrain = Train & Partial<TrainDiscoverItem>;

export function TrainDiscovery({
  currentLanguage = "en",
  initialQuery = "",
  initialFromStation = "",
  initialToStation = "",
  onJourneyCreated,
  onExploreDestination,
  onOpenAuth,
  mode = "discovery",
}: TrainDiscoveryProps) {
  const [searchQuery, setSearchQuery] = useState(initialQuery);
  const [fromFilter, setFromFilter] = useState(initialFromStation);
  const [toFilter, setToFilter] = useState(initialToStation);
  const [selectedCategory, setSelectedCategory] = useState("All");
  const [departureWindow, setDepartureWindow] = useState("all");

  const [isSearching, setIsSearching] = useState(false);
  const [trainResults, setTrainResults] = useState<DisplayTrain[]>([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalMatching, setTotalMatching] = useState(0);
  const [hasNext, setHasNext] = useState(false);
  const [hasPrevious, setHasPrevious] = useState(false);
  const [lastQueryMode, setLastQueryMode] = useState<"search" | "discover">("discover");
  const [includeHistorical, setIncludeHistorical] = useState(true);
  const [catalogueStatus, setCatalogueStatus] = useState<CatalogueStatus | null>(null);
  const [catalogueCount, setCatalogueCount] = useState<number>(0);
  const [catalogueDetail, setCatalogueDetail] = useState<string | null>(null);
  const [mediaMap, setMediaMap] = useState<Record<string, MediaAttribution>>({});
  const [selectedTrain, setSelectedTrain] = useState<DisplayTrain | null>(null);
  const [route, setRoute] = useState<TrainRoute | null>(null);
  const [isLoadingRoute, setIsLoadingRoute] = useState(false);

  // Journey Form state
  const [boardingStation, setBoardingStation] = useState("");
  const [destinationStation, setDestinationStation] = useState("");
  const [journeyDate, setJourneyDate] = useState(() => new Date().toISOString().split("T")[0]);
  const [coach, setCoach] = useState("");
  const [berth, setBerth] = useState("");
  const [pnr, setPnr] = useState("");

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const t = useTranslation(currentLanguage);

  // Load initial visual trains from backend when routed via dashboard search or category filter
  useEffect(() => {
    if (initialFromStation || initialToStation) {
      setFromFilter(initialFromStation);
      setToFilter(initialToStation);
      runFilterDiscover({ from_station: initialFromStation, to_station: initialToStation });
    } else if (initialQuery) {
      setSearchQuery(initialQuery);
      runTextSearch(initialQuery);
    }
  }, [initialQuery, initialFromStation, initialToStation]);

  // Fetch attributed category media once per unique category shown
  useEffect(() => {
    const categories = Array.from(new Set(trainResults.map((tr) => tr.train_type)));
    categories.forEach((cat) => {
      if (!mediaMap[cat]) {
        getTrainCategoryMedia(cat).then((res) => {
          if (res?.media) {
            setMediaMap((prev) => ({ ...prev, [cat]: res.media }));
          }
        });
      }
    });
  }, [trainResults]);

  const isHistoricalRecord = (tr: Partial<Train> | Partial<TrainRoute>): boolean => {
    const freshness = tr.data_freshness || tr.provenance?.freshness;
    return Boolean(tr.is_historical_archival || freshness === "HISTORICAL");
  };

  const formatOperatingDays = (tr: Partial<Train>): string => {
    if (tr.operating_days_verified === false || !tr.operating_days || tr.operating_days.length === 0) {
      return isHistoricalRecord(tr) ? "Running days unverified (2017 archive)" : "Schedule days unverified";
    }
    return tr.operating_days.length === 7 ? "Runs Daily" : tr.operating_days.join(", ");
  };

  const runTextSearch = async (q: string, targetPage = 1) => {
    setIsSearching(true);
    setErrorMessage(null);
    setSelectedTrain(null);
    setRoute(null);
    setLastQueryMode("search");
    try {
      let results: Train[] = [];
      let meta: ReturnType<typeof getLastTrainSearchMeta> = null;

      if (targetPage === 1) {
        results = await searchTrains(q.trim());
        meta = getLastTrainSearchMeta();
      } else {
        const resp = await searchTrainsPaginated(q.trim(), targetPage, 24);
        results = resp.results || [];
        meta = resp;
      }

      setTrainResults(results);
      setPage(meta?.page ?? targetPage);
      setTotalPages(meta?.total_pages ?? 1);
      setTotalMatching(meta?.total_matching ?? results.length);
      setHasNext(Boolean(meta?.has_next));
      setHasPrevious(Boolean(meta?.has_previous));
      if (meta?.catalogue_status) {
        setCatalogueStatus(meta.catalogue_status);
        setCatalogueCount(meta.catalogue_trains_count ?? 0);
        setCatalogueDetail(meta.status_detail ?? null);
      }

      if (results.length === 0) {
        const suffix =
          meta?.catalogue_status === "STARTER_FALLBACK_ONLY"
            ? " (Currently searching starter baseline only; full open-data timetable is pending ingestion.)"
            : "";
        setErrorMessage(
          `No trains found matching "${q}"${suffix}. Try searching by train number (e.g. 20607, 12951, 12004), name ("Vande Bharat", "Rajdhani"), or station ("MAS", "SBC", "NDLS").`
        );
      }
    } catch (err: any) {
      setTrainResults([]);
      if (typeof err?.message === "string" && err.message.toLowerCase().includes("unavailable")) {
        setCatalogueStatus("UNAVAILABLE");
      }
      setErrorMessage(err.message || "Failed to query train directory. Ensure backend service is running.");
    } finally {
      setIsSearching(false);
    }
  };

  const runFilterDiscover = async (overrides?: {
    category?: string;
    departure_window?: string;
    from_station?: string;
    to_station?: string;
    include_historical?: boolean;
    page?: number;
  }) => {
    setIsSearching(true);
    setErrorMessage(null);
    setSelectedTrain(null);
    setRoute(null);
    setLastQueryMode("discover");
    try {
      const cat = overrides?.category ?? selectedCategory;
      const win = overrides?.departure_window ?? departureWindow;
      const fromSt = overrides?.from_station ?? fromFilter;
      const toSt = overrides?.to_station ?? toFilter;
      const incHist = overrides?.include_historical ?? includeHistorical;
      const targetPage = overrides?.page ?? 1;

      const resp = await discoverTrains({
        q: searchQuery.trim() || undefined,
        from_station: fromSt.trim() || undefined,
        to_station: toSt.trim() || undefined,
        category: cat,
        departure_window: win,
        include_historical: incHist,
        page: targetPage,
        limit: 24,
      });
      setTrainResults(resp.results);
      setPage(resp.page ?? targetPage);
      setTotalPages(resp.total_pages ?? 1);
      setTotalMatching(resp.total_matching ?? resp.results.length);
      setHasNext(Boolean(resp.has_next));
      setHasPrevious(Boolean(resp.has_previous));
      if (resp.catalogue_status) {
        setCatalogueStatus(resp.catalogue_status);
        setCatalogueCount(resp.catalogue_trains_count ?? 0);
        setCatalogueDetail(resp.status_detail ?? null);
      }
      if (resp.results.length === 0) {
        setErrorMessage("No trains match those route/category filters. Try broadening your selection.");
      }
    } catch (err: any) {
      setTrainResults([]);
      if (typeof err?.message === "string" && err.message.toLowerCase().includes("unavailable")) {
        setCatalogueStatus("UNAVAILABLE");
      }
      setErrorMessage(err.message || "Failed to load trains.");
    } finally {
      setIsSearching(false);
    }
  };

  const handlePageChange = (nextPage: number) => {
    if (nextPage < 1 || nextPage > totalPages) return;
    if (lastQueryMode === "search" && searchQuery.trim()) {
      runTextSearch(searchQuery.trim(), nextPage);
    } else {
      runFilterDiscover({ page: nextPage });
    }
  };

  const handleSearch = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (searchQuery.trim()) {
      await runTextSearch(searchQuery.trim());
    } else {
      await runFilterDiscover();
    }
  };

  const handleSelectTrain = async (train: DisplayTrain) => {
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
        setBoardingStation(train.boarding_station_code || loadedRoute.halts[0].station_code);
        setDestinationStation(train.alighting_station_code || loadedRoute.halts[loadedRoute.halts.length - 1].station_code);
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

    if (!boardingStation || !destinationStation) {
      setErrorMessage("Please select both boarding and destination stations.");
      return;
    }

    if (boardingStation === destinationStation) {
      setErrorMessage("Boarding and destination stations cannot be identical.");
      return;
    }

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

    if (!journeyDate) {
      setErrorMessage("Please select a valid journey date.");
      return;
    }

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
        `Journey for train ${created.train_number} saved! Journey Guardian is now armed for ${destinationStation}.`
      );
      if (onJourneyCreated) {
        setTimeout(() => {
          onJourneyCreated(created);
        }, 650);
      }
    } catch (err: any) {
      if (err?.message === "AUTH_REQUIRED") {
        setErrorMessage("Please sign in to save personal journeys and sync Journey Guardian alerts across devices.");
        onOpenAuth?.();
      } else {
        setErrorMessage(err.message || "Failed to register journey.");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <PhotographicHero
        section={mode === "planner" ? "planner" : "discovery"}
        compact
        eyebrow={mode === "planner" ? "Interactive Journey Planner" : "Visual Rail Discovery"}
        title={mode === "planner" ? "Scenic Routes & Protected Journey Planning" : "Explore Iconic Indian Railways Express Corridors"}
        subtitle="Browse curated routes and 2017 archival baseline timetables, inspect scheduled halts, and arm Journey Guardian alerts."
      />

      {/* Search & Filter Hero Card */}
      <Card variant="accent" className="p-6 sm:p-8 space-y-5">
        <div className="max-w-3xl">
          <div className="flex items-center gap-2 text-xs font-bold text-sky-700 uppercase tracking-wider mb-1.5">
            <Search className="w-4 h-4 text-sky-600" />
            <span>{mode === "planner" ? "Interactive Journey Planner" : t.trainDiscovery}</span>
          </div>
          <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
            {mode === "planner" ? "Plan & Protect Your Upcoming Journey" : "Visual Train Discovery"}
          </h2>
          <p className="text-xs sm:text-sm text-slate-600 mt-1">
            Explore Indian Railways timetables (curated verified schedules and 2017 historical archival baseline) by train number, service category, route halts, and departure window.
          </p>
        </div>

        {/* Main Search Bar */}
        <form onSubmit={handleSearch} className="flex flex-col sm:flex-row gap-2.5 max-w-3xl">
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

        {/* Quick Suggestions + Browse All */}
        <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
          <span className="font-semibold text-slate-600">Popular:</span>
          {["20607", "12951", "12004", "22691"].map((code) => (
            <button
              key={code}
              type="button"
              onClick={() => {
                setSearchQuery(code);
                runTextSearch(code);
              }}
              className="px-2.5 py-1 rounded-lg bg-white hover:bg-sky-50 text-slate-700 hover:text-sky-700 font-mono text-[11px] font-bold border border-slate-200 shadow-2xs transition-colors"
            >
              {code}
            </button>
          ))}
          <button
            type="button"
            onClick={() => {
              setSearchQuery("");
              setSelectedCategory("All");
              runFilterDiscover({ category: "All" });
            }}
            className="px-3 py-1 rounded-lg bg-teal-50 hover:bg-teal-100 text-teal-800 border border-teal-200 font-semibold text-[11px] transition-colors"
          >
            Browse Full Catalogue
          </button>
        </div>

        {/* Category & Departure Window Filter Pills */}
        <div className="pt-4 border-t border-sky-200/60 space-y-3">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mr-1 flex items-center gap-1">
              <SlidersHorizontal className="w-3.5 h-3.5 text-sky-600" /> Category:
            </span>
            {CATEGORY_FILTERS.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => {
                  setSelectedCategory(cat);
                  setSearchQuery("");
                  runFilterDiscover({ category: cat });
                }}
                className={`px-3 py-1 rounded-full text-xs font-semibold transition-all border ${
                  selectedCategory === cat
                    ? "bg-sky-600 text-white border-sky-600 shadow-2xs"
                    : "bg-white text-slate-600 border-slate-200 hover:border-sky-300"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mr-1">Departure:</span>
            {DEPARTURE_WINDOWS.map((win) => (
              <button
                key={win.id}
                type="button"
                onClick={() => {
                  setDepartureWindow(win.id);
                  setSearchQuery("");
                  runFilterDiscover({ departure_window: win.id });
                }}
                className={`px-2.5 py-1 rounded-full text-[11px] font-semibold transition-all border ${
                  departureWindow === win.id
                    ? "bg-teal-600 text-white border-teal-600 shadow-2xs"
                    : "bg-white text-slate-600 border-slate-200 hover:border-teal-300"
                }`}
              >
                {win.label}
              </button>
            ))}
            <button
              type="button"
              onClick={() => {
                const next = !includeHistorical;
                setIncludeHistorical(next);
                runFilterDiscover({ include_historical: next, page: 1 });
              }}
              className={`ml-auto px-2.5 py-1 rounded-full text-[11px] font-semibold transition-all border ${
                includeHistorical
                  ? "bg-amber-50 text-amber-800 border-amber-300"
                  : "bg-white text-slate-500 border-slate-200"
              }`}
            >
              {includeHistorical ? "Including 2017 Archival Baseline" : "Verified Schedules Only"}
            </button>
          </div>
        </div>
      </Card>

      {/* Catalogue Availability Notice */}
      {catalogueStatus === "UNAVAILABLE" && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-300 text-rose-900 flex items-center gap-3 text-xs sm:text-sm">
          <AlertCircle className="w-5 h-5 shrink-0 text-rose-600" />
          <div>
            <p className="font-bold">Railway Catalogue Temporarily Unavailable</p>
            <p className="text-xs text-rose-800">{catalogueDetail || "Database connection failed in production."}</p>
          </div>
        </div>
      )}
      {catalogueStatus === "STARTER_FALLBACK_ONLY" && (
        <div className="px-4 py-2.5 rounded-xl bg-amber-50/90 border border-amber-200 text-amber-900 flex items-center justify-between gap-2 text-xs">
          <span>
            <strong>Starter Catalogue Active ({catalogueCount} curated schedules):</strong>{" "}
            {catalogueDetail || "Full open-data archival baseline is pending ingestion."}
          </span>
        </div>
      )}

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

      {/* Visual Train Search Results Grid */}
      {trainResults.length > 0 && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <TrainIcon className="w-4 h-4 text-sky-600" /> {t.availableTrains} ({totalMatching || trainResults.length})
            </h3>
            <span className="text-xs text-slate-500 font-medium">
              {catalogueStatus === "DATABASE_BACKED"
                ? `MongoDB Catalogue (${catalogueCount} trains) • Page ${page} of ${totalPages}`
                : "Select any train to inspect stops & arm alerts"}
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {trainResults.map((tr) => (
              <div
                key={tr.train_number}
                onClick={() => handleSelectTrain(tr)}
                className={`rounded-2xl border overflow-hidden transition-all cursor-pointer flex flex-col justify-between bg-white ${
                  selectedTrain?.train_number === tr.train_number
                    ? "border-sky-500 shadow-md ring-2 ring-sky-200"
                    : "border-slate-200 hover:border-sky-300 hover:shadow-md"
                }`}
              >
                {/* Top Attributed Train Visual */}
                <div className="p-3 pb-0">
                  <MediaImage
                    media={mediaMap[tr.train_type]}
                    fallbackType="train"
                    title={`${tr.train_type} Service`}
                    className="h-32 w-full"
                    showAttribution={true}
                  />
                </div>

                <div className="p-5 space-y-3 flex-1 flex flex-col justify-between">
                  <div>
                    <div className="flex items-center justify-between mb-2">
                      <span className="font-mono font-bold text-base text-sky-700 bg-sky-50 px-2.5 py-0.5 rounded-lg border border-sky-200">
                        {tr.train_number}
                      </span>
                      <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold tracking-wider uppercase bg-orange-50 text-orange-700 border border-orange-200">
                        {tr.train_type}
                      </span>
                    </div>

                    <h4 className="font-bold text-slate-900 text-sm line-clamp-2">{tr.train_name}</h4>
                  </div>

                  {/* Schedule & Route Summary */}
                  <div className="pt-3 border-t border-slate-100 space-y-2 text-xs">
                    <div className="flex items-center justify-between text-slate-800 font-semibold">
                      <div>
                        <span className="font-mono text-sm">{tr.boarding_station_code || tr.origin_station_code}</span>
                        {tr.departure_time && (
                          <span className="block text-[11px] text-slate-500 font-normal">{tr.departure_time}</span>
                        )}
                      </div>

                      <div className="flex flex-col items-center px-2">
                        {tr.duration_label && (
                          <span className="text-[10px] font-bold text-teal-700 bg-teal-50 px-2 py-0.5 rounded-full border border-teal-200 mb-0.5">
                            {tr.duration_label}
                          </span>
                        )}
                        <ArrowRight className="w-3.5 h-3.5 text-slate-400 rtl-flip" />
                      </div>

                      <div className="text-right">
                        <span className="font-mono text-sm">{tr.alighting_station_code || tr.destination_station_code}</span>
                        {tr.arrival_time && (
                          <span className="block text-[11px] text-slate-500 font-normal">{tr.arrival_time}</span>
                        )}
                      </div>
                    </div>

                    <div className="flex items-center justify-between gap-1 text-[11px] text-slate-500">
                      <span className="truncate">{formatOperatingDays(tr)}</span>
                      <span className="shrink-0">{tr.segment_distance_km || tr.total_distance_km} km</span>
                    </div>

                    <div className="pt-1 flex items-center justify-between gap-1.5">
                      <ProvenanceBadge
                        freshness={(tr.data_freshness as any) || (tr.provenance?.freshness as any) || "VERIFIED_SCHEDULE"}
                        sourceLabel={isHistoricalRecord(tr) ? "Historical 2017 Archival" : "Verified Schedule"}
                      />
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>

          {totalPages > 1 && (
            <div className="flex items-center justify-between pt-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={!hasPrevious || isSearching}
                onClick={() => handlePageChange(page - 1)}
              >
                Previous
              </Button>
              <span className="text-xs font-semibold text-slate-600">
                Page {page} of {totalPages} ({totalMatching} matches)
              </span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={!hasNext || isSearching}
                onClick={() => handlePageChange(page + 1)}
              >
                Next
              </Button>
            </div>
          )}
        </div>
      )}

      {/* Selected Train Route & Journey Configuration Panel */}
      {selectedTrain && (
        <Card className="p-6 sm:p-8 space-y-6">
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
                <strong className="text-slate-700">{formatOperatingDays(selectedTrain)}</strong> | Classes:{" "}
                <strong className="text-slate-700">
                  {selectedTrain.classes && selectedTrain.classes.length > 0
                    ? selectedTrain.classes.join(", ")
                    : "Unverified (archival)"}
                </strong>
              </p>
              {isHistoricalRecord(selectedTrain) && (
                <p className="mt-2 px-3 py-1.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 text-xs font-medium">
                  Historical 2017 Archival Schedule ({selectedTrain.dataset_version || "OGD-2017"}): Static baseline timetable — not live running data and operating days are unverified.
                </p>
              )}
            </div>
            <div className="flex items-center gap-2 shrink-0 flex-wrap">
              <Button
                type="button"
                variant="outline"
                size="sm"
                leftIcon={<Globe2 className="w-3.5 h-3.5 text-orange-500" />}
                onClick={() => onExploreDestination?.(destinationStation || selectedTrain.destination_station_code)}
              >
                Explore {destinationStation || selectedTrain.destination_station_code}
              </Button>
              <ProvenanceBadge
                freshness={(selectedTrain.data_freshness as any) || (selectedTrain.provenance?.freshness as any) || "VERIFIED_SCHEDULE"}
              />
            </div>
          </div>

          {isLoadingRoute ? (
            <div className="py-12 flex flex-col items-center justify-center gap-3 text-slate-400">
              <Loader2 className="w-7 h-7 animate-spin text-sky-600" />
              <p className="text-xs text-slate-500 font-medium">
                Loading {isHistoricalRecord(selectedTrain) ? "2017 historical archival" : "verified"} timetable halts and sequence...
              </p>
            </div>
          ) : route ? (
            <div className="space-y-6">
              {/* Route Timetable Halts */}
              <div>
                <h4 className="text-sm font-bold text-slate-900 mb-3 flex items-center gap-2">
                  <Clock className="w-4 h-4 text-sky-600" /> Route Timetable ({route.halts.length} stations)
                </h4>
                <div className="flex gap-3 overflow-x-auto pb-3 pt-1">
                  {route.halts.map((halt, idx) => (
                    <div
                      key={`${halt.station_code}_${idx}`}
                      className="shrink-0 p-3.5 rounded-xl bg-slate-50 border border-slate-200 min-w-[165px] space-y-1.5 shadow-2xs"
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
                        <option key={`${h.station_code}_${i}`} value={h.station_code}>
                          #{i + 1} {h.station_name} ({h.station_code})
                        </option>
                      ))}
                    </select>
                  </div>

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
                        <option key={`${h.station_code}_${i}`} value={h.station_code}>
                          #{i + 1} {h.station_name} ({h.station_code})
                        </option>
                      ))}
                    </select>
                  </div>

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
