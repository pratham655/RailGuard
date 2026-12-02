"use client";

import React, { useState, useEffect } from "react";
import {
  Globe2,
  MapPin,
  Search,
  Bookmark,
  BookmarkCheck,
  Clock,
  Ticket,
  ExternalLink,
  Info,
  Sparkles,
  Utensils,
  Landmark,
  Loader2,
  Compass,
  AlertCircle,
} from "lucide-react";
import {
  DestinationDiscoveryResponse,
  Station,
  exploreDestination,
  searchDestinations,
} from "@/lib/api";
import { LanguageCode } from "@/lib/i18n";
import { useExtraTranslation } from "@/lib/i18n_extra";
import { Card } from "./ui/Card";
import { Button } from "./ui/Button";
import { ProvenanceBadge } from "./ui/Badge";
import { MediaImage } from "./ui/MediaImage";
import { PhotographicHero } from "./ui/PhotographicHero";

export interface SavedPlaceRecord {
  id: string;
  title: string;
  station_code: string;
  city: string;
  category: string;
  summary?: string | null;
  distance_km?: number | null;
  official_url?: string | null;
  saved_at_utc: string;
}

interface DestinationExplorerProps {
  initialStationCode?: string;
  currentLanguage?: LanguageCode;
  focusSection?: "overview" | "places";
  savedPlaces?: SavedPlaceRecord[];
  onToggleSavePlace?: (place: SavedPlaceRecord) => void;
  onPlanJourneyTo?: (stationCode: string) => void;
}

export function DestinationExplorer({
  initialStationCode = "MYS",
  currentLanguage = "en",
  focusSection = "overview",
  savedPlaces = [],
  onToggleSavePlace,
  onPlanJourneyTo,
}: DestinationExplorerProps) {
  const ex = useExtraTranslation(currentLanguage);
  const [stationCode, setStationCode] = useState(initialStationCode);
  const [featuredHubs, setFeaturedHubs] = useState<Station[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [destination, setDestination] = useState<DestinationDiscoveryResponse | null>(null);
  const [selectedCategory, setSelectedCategory] = useState("all");
  const [isLoading, setIsLoading] = useState(false);
  const [isSearchingHubs, setIsSearchingHubs] = useState(false);
  const [hubSearchStatus, setHubSearchStatus] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Sync if user changes active journey destination externally
  useEffect(() => {
    if (initialStationCode) {
      setStationCode(initialStationCode);
    }
  }, [initialStationCode]);

  // Load featured destination railway hubs from backend (never hardcoded)
  useEffect(() => {
    searchDestinations("")
      .then(setFeaturedHubs)
      .catch(() => {});
  }, []);

  // Load destination guide when selected station changes
  useEffect(() => {
    let cancelled = false;
    async function load() {
      setIsLoading(true);
      setErrorMsg(null);
      try {
        const data = await exploreDestination(stationCode);
        if (!cancelled) {
          setDestination(data);
        }
      } catch (err: any) {
        if (!cancelled) {
          setErrorMsg(err?.message || "Unable to fetch destination information.");
        }
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [stationCode]);

  const handleHubSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchQuery.trim();
    if (!q) return;
    setIsSearchingHubs(true);
    setHubSearchStatus(null);
    try {
      const matches = await searchDestinations(q);
      setFeaturedHubs(matches);
      if (matches.length > 0) {
        setStationCode(matches[0].code);
      } else {
        setHubSearchStatus(`No railway destination stations matched "${q}". Try another city or station code.`);
      }
    } catch (err: any) {
      setHubSearchStatus(err?.message || "Failed to search destination hubs.");
    } finally {
      setIsSearchingHubs(false);
    }
  };

  const isSaved = (id: string) => savedPlaces.some((p) => p.id === id);

  const attractionCategories = ["all", "heritage", "landmark", "museum", "cultural", "park", "market", "food"];
  const filteredAttractions = (destination?.attractions || []).filter((item) =>
    selectedCategory === "all" ? true : item.category === selectedCategory
  );

  return (
    <div className="space-y-6">
      <PhotographicHero
        section="destinations"
        compact
        eyebrow="Indian Railways Heritage & Tourism"
        title="Scenic Terminals & Local Destination Guides"
        subtitle="Explore cultural landmarks, local culinary specialties, and curated attractions near major railway junctions."
      />

      {/* Header & Destination Hub Search */}
      <Card variant="accent" className="p-6 sm:p-8 space-y-5">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="max-w-2xl">
            <div className="flex items-center gap-2 text-xs font-bold text-orange-600 uppercase tracking-wider mb-1.5">
              <Globe2 className="w-4 h-4" />
              <span>{focusSection === "places" ? ex.placesAttractions : ex.exploreDestinations}</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
              Discover Your Railway Destination
            </h1>
            <p className="text-xs sm:text-sm text-slate-600 mt-1">
              Explore iconic landmarks, local food scenes, and verified station distances anchored on Indian Railways terminals.
            </p>
          </div>

          <form onSubmit={handleHubSearch} className="flex gap-2 w-full lg:w-80">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="City or code (Mysuru, BSB, AGC)..."
                className="w-full pl-9 pr-3 py-2.5 rounded-xl bg-white border border-slate-300 text-xs text-slate-900 placeholder-slate-400 focus:outline-none focus:border-sky-500"
              />
            </div>
            <Button type="submit" variant="primary" size="md" disabled={isSearchingHubs}>
              {isSearchingHubs ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : "Go"}
            </Button>
          </form>
        </div>

        {hubSearchStatus && (
          <div className="px-3.5 py-2 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
            <span>{hubSearchStatus}</span>
          </div>
        )}

        {/* Dynamic Hub Switcher Strip from Backend Station Directory */}
        {featuredHubs.length > 0 && (
          <div className="flex items-center gap-2 overflow-x-auto pb-1">
            {featuredHubs.slice(0, 12).map((hub) => (
              <button
                key={hub.code}
                type="button"
                onClick={() => setStationCode(hub.code)}
                className={`shrink-0 px-3 py-1.5 rounded-full text-xs font-semibold border transition-all flex items-center gap-1.5 ${
                  stationCode === hub.code
                    ? "bg-orange-500 text-white border-orange-500 shadow-xs"
                    : "bg-white text-slate-700 border-slate-200 hover:border-orange-300"
                }`}
              >
                <span>{hub.city || hub.name}</span>
                <span className={`font-mono text-[10px] ${stationCode === hub.code ? "text-orange-100" : "text-slate-400"}`}>
                  {hub.code}
                </span>
              </button>
            ))}
          </div>
        )}
      </Card>

      {errorMsg && (
        <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 flex items-center gap-2 text-xs">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {isLoading ? (
        <div className="py-16 flex flex-col items-center justify-center gap-3 text-slate-500">
          <Loader2 className="w-8 h-8 animate-spin text-sky-600" />
          <p className="text-xs font-medium">Loading destination overview and nearby landmarks from open knowledge feeds...</p>
        </div>
      ) : destination ? (
        (() => {
          const hasCoords =
            typeof destination.latitude === "number" &&
            typeof destination.longitude === "number" &&
            Number.isFinite(destination.latitude) &&
            Number.isFinite(destination.longitude);
          const displayCity = destination.city || destination.station_name;
          const platformText =
            destination.platforms_count !== null && destination.platforms_count !== undefined
              ? `${destination.platforms_count} Platforms`
              : "Platform count unavailable";
          const coordText = hasCoords
            ? ` at coordinates ${destination.latitude!.toFixed(4)}°N, ${destination.longitude!.toFixed(4)}°E.`
            : ". Location coordinates unavailable in the station directory.";

          return (
        <div className="space-y-6">
          {/* Travel Magazine Overview Card */}
          <Card variant="elevated" className="overflow-hidden">
            <div className="grid grid-cols-1 lg:grid-cols-12">
              <div className="lg:col-span-5 p-4">
                <MediaImage
                  media={destination.hero_image}
                  fallbackType="destination"
                  title={destination.overview_title}
                  className="h-60 lg:h-full min-h-[240px] w-full"
                />
              </div>

              <div className="lg:col-span-7 p-6 sm:p-8 flex flex-col justify-between space-y-4">
                <div className="space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-teal-50 text-teal-800 border border-teal-200 text-[11px] font-bold">
                      <MapPin className="w-3.5 h-3.5 text-teal-600" />
                      {destination.station_name} ({destination.station_code}) • {platformText}
                    </span>
                    <ProvenanceBadge freshness={(destination.provenance?.freshness as any) || "VERIFIED_SCHEDULE"} sourceLabel="Open Knowledge + Station DB" />
                  </div>

                  <h2 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight">
                    {destination.overview_title}
                  </h2>

                  {!hasCoords && (
                    <div className="px-3 py-1.5 rounded-lg bg-slate-100 border border-slate-200 text-slate-700 text-xs flex items-center gap-2">
                      <MapPin className="w-3.5 h-3.5 text-slate-500 shrink-0" />
                      <span>Location coordinates unavailable for {destination.station_code}; distance-based landmark discovery is disabled.</span>
                    </div>
                  )}

                  <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                    {destination.overview_summary ||
                      `${displayCity}${destination.state ? ` (${destination.state})` : ""} is served directly by ${destination.station_name} (${destination.station_code})${coordText}`}
                  </p>
                </div>

                <div className="pt-4 border-t border-slate-100 flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2">
                    {onPlanJourneyTo && (
                      <Button
                        variant="primary"
                        size="sm"
                        leftIcon={<Compass className="w-3.5 h-3.5" />}
                        onClick={() => onPlanJourneyTo(destination.station_code)}
                      >
                        Find Trains to {displayCity}
                      </Button>
                    )}
                    {onToggleSavePlace && (
                      <Button
                        variant="outline"
                        size="sm"
                        leftIcon={
                          isSaved(`city_${destination.station_code}`) ? (
                            <BookmarkCheck className="w-3.5 h-3.5 text-orange-500" />
                          ) : (
                            <Bookmark className="w-3.5 h-3.5" />
                          )
                        }
                        onClick={() =>
                          onToggleSavePlace({
                            id: `city_${destination.station_code}`,
                            title: destination.overview_title,
                            station_code: destination.station_code,
                            city: displayCity,
                            category: "Destination Hub",
                            summary: destination.overview_summary,
                            official_url: destination.wiki_url,
                            saved_at_utc: new Date().toISOString(),
                          })
                        }
                      >
                        {isSaved(`city_${destination.station_code}`) ? "Saved Destination" : "Save Destination"}
                      </Button>
                    )}
                  </div>

                  {destination.wiki_url && (
                    <a
                      href={destination.wiki_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-xs font-semibold text-sky-600 hover:underline inline-flex items-center gap-1"
                    >
                      City Encyclopedia <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                </div>
              </div>
            </div>
          </Card>

          {/* Horizontal Gallery Strip (when verified images available) */}
          {destination.gallery && destination.gallery.length > 1 && (
            <div className="space-y-3">
              <h3 className="text-sm font-bold text-slate-800 flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-orange-500" /> Attributed Destination Gallery
              </h3>
              <div className="flex gap-4 overflow-x-auto pb-2">
                {destination.gallery.map((img, i) => (
                  <div key={i} className="shrink-0 w-64">
                    <MediaImage media={img} title={img.alt_text} className="h-36 w-full" />
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Places Worth Visiting */}
          <div className="space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <h3 className="text-lg font-extrabold text-slate-900 flex items-center gap-2">
                <Landmark className="w-5 h-5 text-sky-600" /> {ex.placesWorthVisiting}
              </h3>

              <div className="flex flex-wrap gap-1.5">
                {attractionCategories.map((cat) => (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => setSelectedCategory(cat)}
                    className={`px-2.5 py-1 rounded-full text-[11px] font-semibold capitalize border transition-all ${
                      selectedCategory === cat
                        ? "bg-sky-600 text-white border-sky-600"
                        : "bg-white text-slate-600 border-slate-200 hover:border-sky-300"
                    }`}
                  >
                    {cat}
                  </button>
                ))}
              </div>
            </div>

            {filteredAttractions.length > 0 ? (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
                {filteredAttractions.map((place) => {
                  const saved = isSaved(place.id);
                  return (
                    <Card key={place.id} className="overflow-hidden flex flex-col justify-between">
                      <div>
                        <div className="p-3 pb-0">
                          <MediaImage
                            media={place.image}
                            fallbackType="attraction"
                            title={place.title}
                            className="h-40 w-full"
                          />
                        </div>
                        <div className="p-5 space-y-2.5">
                          <div className="flex items-center justify-between gap-2">
                            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-amber-50 text-amber-800 border border-amber-200">
                              {place.category}
                            </span>
                            {place.straight_line_distance_km !== null && place.straight_line_distance_km !== undefined && (
                              <span className="text-[11px] font-semibold text-teal-700 bg-teal-50 px-2 py-0.5 rounded-full border border-teal-200">
                                ~{place.straight_line_distance_km} km from {destination.station_code}
                              </span>
                            )}
                          </div>

                          <h4 className="font-bold text-slate-900 text-base leading-snug">{place.title}</h4>
                          {place.summary && (
                            <p className="text-xs text-slate-600 line-clamp-3 leading-relaxed">{place.summary}</p>
                          )}
                        </div>
                      </div>

                      <div className="px-5 pb-5 pt-3 border-t border-slate-100 space-y-2 text-[11px]">
                        <div className="flex items-center justify-between text-slate-500">
                          <span className="flex items-center gap-1">
                            <Clock className="w-3.5 h-3.5 text-slate-400" />
                            {place.opening_hours || "Hours: Verify locally"}
                          </span>
                          <span className="flex items-center gap-1">
                            <Ticket className="w-3.5 h-3.5 text-slate-400" />
                            {place.entry_fee || "Fee: Check site"}
                          </span>
                        </div>

                        <div className="flex items-center justify-between pt-1">
                          {place.official_url ? (
                            <a
                              href={place.official_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-sky-600 font-semibold hover:underline inline-flex items-center gap-1"
                            >
                              Open Guide <ExternalLink className="w-3 h-3" />
                            </a>
                          ) : (
                            <span className="text-slate-400">{place.source_label}</span>
                          )}

                          {onToggleSavePlace && (
                            <button
                              type="button"
                              onClick={() =>
                                onToggleSavePlace({
                                  id: place.id,
                                  title: place.title,
                                  station_code: destination.station_code,
                                  city: displayCity,
                                  category: place.category,
                                  summary: place.summary,
                                  distance_km: place.straight_line_distance_km,
                                  official_url: place.official_url,
                                  saved_at_utc: new Date().toISOString(),
                                })
                              }
                              className={`inline-flex items-center gap-1 font-semibold px-2 py-1 rounded-lg transition-colors ${
                                saved ? "text-orange-600 bg-orange-50" : "text-slate-600 hover:bg-slate-100"
                              }`}
                            >
                              {saved ? <BookmarkCheck className="w-3.5 h-3.5" /> : <Bookmark className="w-3.5 h-3.5" />}
                              <span>{saved ? "Saved" : "Save"}</span>
                            </button>
                          )}
                        </div>
                      </div>
                    </Card>
                  );
                })}
              </div>
            ) : (
              <Card className="p-6 text-center text-xs text-slate-500 space-y-2">
                <p className="font-semibold text-slate-700">
                  No attraction items returned in this category ({destination.capabilities.external_fetch_status}).
                </p>
                <p>
                  {destination.capabilities.external_fetch_status === "OFFLINE_OR_TIMEOUT"
                    ? "Open knowledge Wikimedia GeoSearch is currently unreachable or offline. Verified railway coordinates remain available."
                    : "Try switching to 'all' categories or selecting another terminal city."}
                </p>
              </Card>
            )}
          </div>

          {/* Local Food & Cultural Experiences */}
          {destination.local_experiences && destination.local_experiences.length > 0 && (
            <div className="space-y-3">
              <h3 className="text-lg font-extrabold text-slate-900 flex items-center gap-2">
                <Utensils className="w-5 h-5 text-orange-500" /> {ex.localExperiences}
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {destination.local_experiences.map((exp) => (
                  <Card key={exp.id} className="p-5 flex gap-4 items-start">
                    <div className="w-24 h-24 shrink-0">
                      <MediaImage media={exp.image} fallbackType="attraction" title={exp.title} className="h-24 w-24" showAttribution={false} />
                    </div>
                    <div className="space-y-1.5 min-w-0">
                      <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-orange-50 text-orange-700 border border-orange-200">
                        {exp.experience_type}
                      </span>
                      <h4 className="font-bold text-slate-900 text-sm truncate">{exp.title}</h4>
                      <p className="text-xs text-slate-600 line-clamp-3">{exp.description}</p>
                    </div>
                  </Card>
                ))}
              </div>
            </div>
          )}

          {/* Data Transparency & External Provider Status */}
          <div className="p-4 rounded-2xl bg-sky-50/70 border border-sky-200/80 text-xs text-sky-900 flex items-start gap-3">
            <Info className="w-4 h-4 text-sky-600 shrink-0 mt-0.5" />
            <div className="space-y-1">
              <p className="font-bold">Data Provenance & External API Notice</p>
              <p className="text-sky-800/90">
                {hasCoords
                  ? "City overviews, landmark coordinates, and photography attributions come from open knowledge feeds (Wikipedia/Wikimedia Commons) combined with Haversine distance from verified railway station coordinates."
                  : "Location coordinates are unavailable for this station in the directory, so straight-line distances cannot be computed. Open knowledge overviews are fetched when available."}{" "}
                {destination.capabilities.missing_credentials_note}
              </p>
            </div>
          </div>
        </div>
          );
        })()
      ) : null}
    </div>
  );
}
