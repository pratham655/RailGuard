"use client";

import React, { useState, useEffect } from "react";
import {
  Accessibility,
  Coffee,
  Navigation,
  Compass,
  CheckCircle2,
  Search,
  ShieldCheck,
  Loader2,
  Train,
  MapPin,
  ExternalLink,
} from "lucide-react";
import { Card } from "./ui/Card";
import { ProvenanceBadge } from "./ui/Badge";
import { MediaImage } from "./ui/MediaImage";
import {
  searchStations,
  getStationFacilities,
  exploreDestination,
  Station,
  StationFacilitiesResponse,
  MediaAttribution,
} from "@/lib/api";

interface StationAssistantProps {
  stationCode?: string;
  onExploreDestination?: (stationCode: string) => void;
}

export function StationAssistant({
  stationCode = "NDLS",
  onExploreDestination,
}: StationAssistantProps) {
  const [activeTab, setActiveTab] = useState<"platform" | "amenities" | "accessibility">("amenities");
  const [currentCode, setCurrentCode] = useState(stationCode);
  const [searchInput, setSearchInput] = useState("");
  const [suggestions, setSuggestions] = useState<Station[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [facilities, setFacilities] = useState<StationFacilitiesResponse | null>(null);
  const [stationPhoto, setStationPhoto] = useState<MediaAttribution | null>(null);
  const [isLoadingFacilities, setIsLoadingFacilities] = useState(false);

  useEffect(() => {
    setCurrentCode(stationCode);
  }, [stationCode]);

  useEffect(() => {
    let cancelled = false;
    async function fetchFac() {
      setIsLoadingFacilities(true);
      try {
        const [res, dest] = await Promise.all([
          getStationFacilities(currentCode),
          exploreDestination(currentCode).catch(() => null),
        ]);
        if (!cancelled) {
          setFacilities(res);
          setStationPhoto(dest?.hero_image || null);
        }
      } catch {
        if (!cancelled) {
          setFacilities(null);
          setStationPhoto(null);
        }
      } finally {
        if (!cancelled) {
          setIsLoadingFacilities(false);
        }
      }
    }
    fetchFac();
    return () => {
      cancelled = true;
    };
  }, [currentCode]);

  const handleSearchStations = async (q: string) => {
    setSearchInput(q);
    if (q.trim().length < 2) {
      setSuggestions([]);
      return;
    }
    setIsSearching(true);
    try {
      const results = await searchStations(q.trim());
      setSuggestions(results.slice(0, 6));
    } catch {
      setSuggestions([]);
    } finally {
      setIsSearching(false);
    }
  };

  const handleSelectStation = (stn: Station) => {
    setCurrentCode(stn.code);
    setSearchInput("");
    setSuggestions([]);
  };

  return (
    <div className="space-y-6">
      {/* Header & Station Search Bar */}
      <Card variant="accent" className="p-6 sm:p-8 space-y-6">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
          <div className="lg:col-span-8 space-y-3">
            <div className="flex flex-wrap items-center gap-2 text-xs font-bold text-sky-700 uppercase tracking-wider">
              <Compass className="w-4 h-4 text-sky-600" />
              <span>Station Explorer & Passenger Services</span>
              {facilities?.provenance && (
                <ProvenanceBadge freshness={(facilities.provenance.freshness as any) || "VERIFIED_SCHEDULE"} />
              )}
            </div>

            <h2 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight">
              {facilities?.station_name || `${currentCode} Railway Station`} ({currentCode})
            </h2>

            <p className="text-xs sm:text-sm text-slate-600">
              {facilities
                ? (() => {
                    const platformLabel =
                      facilities.platforms_count !== null && facilities.platforms_count !== undefined
                        ? `${facilities.platforms_count} Platforms`
                        : "Platform count not available";
                    const locParts = [facilities.city, facilities.state].filter(Boolean);
                    const locLabel = locParts.length > 0 ? locParts.join(", ") : null;
                    const dirLabel =
                      facilities.facilities_verified === false
                        ? "Station Directory (facility records unavailable)"
                        : "Listed Amenities & Accessibility Directory";
                    return [platformLabel, locLabel, dirLabel].filter(Boolean).join(" • ");
                  })()
                : "Querying Indian Railways station directory..."}
            </p>

            {/* Quick Search Box */}
            <div className="relative max-w-md pt-1">
              <div className="relative">
                <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  placeholder="Search station by code or city (NDLS, MYS, MAS, BSB)..."
                  value={searchInput}
                  onChange={(e) => handleSearchStations(e.target.value)}
                  className="w-full pl-10 pr-10 py-2.5 rounded-xl bg-white border border-slate-300 text-xs text-slate-900 placeholder-slate-400 focus:outline-none focus:border-sky-500 shadow-xs"
                />
                {isSearching && (
                  <Loader2 className="w-4 h-4 animate-spin text-sky-600 absolute right-3.5 top-1/2 -translate-y-1/2" />
                )}
              </div>

              {suggestions.length > 0 && (
                <div className="absolute left-0 right-0 mt-1.5 bg-white border border-slate-200 rounded-xl shadow-xl py-1 z-40">
                  {suggestions.map((stn) => (
                    <button
                      key={stn.code}
                      onClick={() => handleSelectStation(stn)}
                      className="w-full text-left px-3.5 py-2 hover:bg-sky-50 text-xs flex items-center justify-between transition-colors"
                    >
                      <span className="font-bold text-slate-900">
                        {stn.name}
                        {stn.city ? <span className="font-normal text-slate-500"> ({stn.city})</span> : null}
                      </span>
                      <span className="font-mono text-sky-600 font-bold">{stn.code}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="lg:col-span-4">
            <MediaImage
              media={stationPhoto}
              fallbackType="destination"
              title={facilities?.station_name || currentCode}
              className="h-40 w-full"
            />
          </div>
        </div>

        {/* Sub-tab switchers */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-sky-200/60">
          <div className="flex items-center gap-1.5 p-1 rounded-xl bg-white border border-slate-200 text-xs font-semibold">
            <button
              onClick={() => setActiveTab("amenities")}
              className={`px-3 py-1.5 rounded-lg transition-all ${
                activeTab === "amenities"
                  ? "bg-sky-600 text-white shadow-xs font-bold"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Verified Amenities ({facilities?.amenities?.length || facilities?.facilities?.length || 0})
            </button>
            <button
              onClick={() => setActiveTab("accessibility")}
              className={`px-3 py-1.5 rounded-lg transition-all ${
                activeTab === "accessibility"
                  ? "bg-sky-600 text-white shadow-xs font-bold"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Accessibility
            </button>
            <button
              onClick={() => setActiveTab("platform")}
              className={`px-3 py-1.5 rounded-lg transition-all ${
                activeTab === "platform"
                  ? "bg-sky-600 text-white shadow-xs font-bold"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Platform Guidance
            </button>
          </div>

          {onExploreDestination && (
            <button
              onClick={() => onExploreDestination(currentCode)}
              className="text-xs font-bold text-orange-600 hover:text-orange-700 hover:underline inline-flex items-center gap-1"
            >
              Explore {facilities?.city || currentCode} Attractions <ExternalLink className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </Card>

      {isLoadingFacilities ? (
        <div className="py-12 flex justify-center">
          <Loader2 className="w-7 h-7 animate-spin text-sky-600" />
        </div>
      ) : !facilities ? (
        <Card className="p-8 text-center text-xs text-slate-500">
          Verified station facility details could not be loaded for {currentCode}. Try searching another major terminal.
        </Card>
      ) : (
        <>
          {/* Tab 1: Amenities */}
          {activeTab === "amenities" && (
            (facilities.amenities || []).length > 0 ? (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {(facilities.amenities || []).map((item, idx) => (
                  <Card key={idx} className="p-5 space-y-2">
                    <div className="flex items-center gap-2 text-sky-700 font-bold text-sm">
                      <Coffee className="w-4 h-4 text-sky-600 shrink-0" />
                      <span>{item.name}</span>
                    </div>
                    <p className="text-xs text-slate-600 flex items-center gap-1.5">
                      <MapPin className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                      <span>{item.location}</span>
                    </p>
                    <p className="text-[11px] font-medium text-emerald-700 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded-md w-fit">
                      {item.operating_hours}
                    </p>
                  </Card>
                ))}
              </div>
            ) : (
              <Card className="p-6 text-center text-xs text-slate-500 space-y-1">
                <p className="font-semibold text-slate-700">Station Amenity Records Unavailable</p>
                <p>No listed amenities are available in the directory for {facilities.station_name} ({facilities.station_code}).</p>
              </Card>
            )
          )}

          {/* Tab 2: Accessibility */}
          {activeTab === "accessibility" && (
            <Card className="p-6 space-y-4">
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Accessibility className="w-5 h-5 text-emerald-600" /> Station Accessibility Features
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs text-slate-700">
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 flex items-center gap-3">
                  <CheckCircle2
                    className={`w-4 h-4 shrink-0 ${
                      facilities.wheelchair_accessible ? "text-emerald-600" : "text-slate-400"
                    }`}
                  />
                  <span>
                    Wheelchair Assistance & Ramps:{" "}
                    <strong>
                      {facilities.wheelchair_accessible === true
                        ? "Listed Available"
                        : facilities.wheelchair_accessible === false
                        ? "Not Listed"
                        : "Availability unknown"}
                    </strong>
                  </span>
                </div>
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 flex items-center gap-3">
                  <CheckCircle2
                    className={`w-4 h-4 shrink-0 ${
                      facilities.escalators_available ? "text-emerald-600" : "text-slate-400"
                    }`}
                  />
                  <span>
                    Escalators / Concourse Lifts:{" "}
                    <strong>
                      {facilities.escalators_available === true
                        ? "Available"
                        : facilities.escalators_available === false
                        ? "Not Listed"
                        : "Availability unknown"}
                    </strong>
                  </span>
                </div>
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 flex items-center gap-3 sm:col-span-2">
                  <ShieldCheck className="w-4 h-4 text-sky-600 shrink-0" />
                  <span>
                    {facilities.accessibility?.divyangjan_support ||
                      "Request Divyangjan assistance at the Station Master office or via RailMadad 139."}
                  </span>
                </div>
              </div>
            </Card>
          )}

          {/* Tab 3: Coach Positioning & Platform Info */}
          {activeTab === "platform" && (
            <Card className="p-6 space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <Navigation className="w-4 h-4 text-sky-600" /> Platform Coach Indicator Guidance
                </h3>
                <span className="text-xs text-amber-800 bg-amber-50 border border-amber-200 px-3 py-1 rounded-full font-semibold w-fit">
                  Always Verify Electronic Platform Boards
                </span>
              </div>

              <div className="p-5 rounded-2xl bg-sky-50/70 border border-sky-200 space-y-3 text-xs text-slate-700">
                <div className="flex items-center gap-2 font-bold text-sky-900 text-sm">
                  <Train className="w-4 h-4 text-sky-600" />
                  <span>
                    {facilities.station_name} ({facilities.station_code}) —{" "}
                    {facilities.platforms_count !== null && facilities.platforms_count !== undefined
                      ? `${facilities.platforms_count} Platform(s)`
                      : "Platform count not available"}
                  </span>
                </div>
                <p className="leading-relaxed">{facilities.coach_position_indicators}</p>
                {facilities.coach_positioning_guide && (
                  <p className="text-slate-600 leading-relaxed">{facilities.coach_positioning_guide}</p>
                )}
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
