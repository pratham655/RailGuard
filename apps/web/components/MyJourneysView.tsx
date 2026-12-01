"use client";

import React, { useState, useEffect } from "react";
import {
  Briefcase,
  Train,
  Calendar,
  MapPin,
  Trash2,
  Share2,
  Radio,
  LogIn,
  Loader2,
  ArrowRight,
  Globe2,
} from "lucide-react";
import { JourneyResponse, listJourneys, deleteJourney } from "@/lib/api";
import { LanguageCode } from "@/lib/i18n";
import { useExtraTranslation } from "@/lib/i18n_extra";
import { useOptionalAuth } from "@/lib/auth";
import { Card } from "./ui/Card";
import { Button } from "./ui/Button";
import { ProvenanceBadge } from "./ui/Badge";

interface MyJourneysViewProps {
  currentLanguage?: LanguageCode;
  onSelectJourney?: (journey: JourneyResponse) => void;
  onPlanNewJourney?: () => void;
  onExploreDestination?: (stationCode: string) => void;
  onOpenAuth?: () => void;
}

export function MyJourneysView({
  currentLanguage = "en",
  onSelectJourney,
  onPlanNewJourney,
  onExploreDestination,
  onOpenAuth,
}: MyJourneysViewProps) {
  const auth = useOptionalAuth();
  const ex = useExtraTranslation(currentLanguage);
  const [journeys, setJourneys] = useState<JourneyResponse[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const loadList = async () => {
    if (!auth?.isAuthenticated) {
      setJourneys([]);
      return;
    }
    setIsLoading(true);
    try {
      const data = await listJourneys();
      setJourneys(data);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadList();
  }, [auth?.isAuthenticated]);

  const handleDelete = async (journeyId: string) => {
    setDeletingId(journeyId);
    try {
      await deleteJourney(journeyId);
      setJourneys((prev) => prev.filter((j) => j.journey_id !== journeyId));
    } finally {
      setDeletingId(null);
    }
  };

  if (!auth?.isAuthenticated) {
    return (
      <Card variant="accent" className="p-8 sm:p-10 text-center max-w-xl mx-auto space-y-4">
        <div className="w-14 h-14 rounded-2xl bg-sky-100 text-sky-600 border border-sky-200 flex items-center justify-center mx-auto">
          <Briefcase className="w-7 h-7" />
        </div>
        <h2 className="text-xl font-extrabold text-slate-900">{ex.myJourneys}</h2>
        <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
          Sign in to save personal journeys, view upcoming itineraries across devices, and synchronize Journey Guardian alarms. Guest train discovery remains open without an account.
        </p>
        <div className="flex flex-wrap justify-center gap-3 pt-2">
          <Button variant="primary" size="md" leftIcon={<LogIn className="w-4 h-4" />} onClick={onOpenAuth}>
            {ex.signIn}
          </Button>
          <Button variant="outline" size="md" onClick={onPlanNewJourney}>
            {ex.discoverTrains}
          </Button>
        </div>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900 tracking-tight">{ex.myJourneys}</h1>
          <p className="text-xs sm:text-sm text-slate-500">
            Your saved personal journeys synchronized with your passenger profile.
          </p>
        </div>
        <Button variant="primary" size="md" leftIcon={<Train className="w-4 h-4" />} onClick={onPlanNewJourney}>
          {ex.planAJourney}
        </Button>
      </div>

      {isLoading ? (
        <div className="py-16 flex justify-center">
          <Loader2 className="w-7 h-7 animate-spin text-sky-600" />
        </div>
      ) : journeys.length === 0 ? (
        <Card className="p-10 text-center space-y-3">
          <MapPin className="w-8 h-8 text-slate-300 mx-auto" />
          <h3 className="text-base font-bold text-slate-900">No Saved Journeys Yet</h3>
          <p className="text-xs text-slate-500 max-w-md mx-auto">
            Search any train route and configure a journey to enable destination alerts and cross-device synchronization.
          </p>
          <div className="pt-2">
            <Button variant="primary" size="sm" onClick={onPlanNewJourney}>
              {ex.planAJourney}
            </Button>
          </div>
        </Card>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {journeys.map((j) => (
            <Card key={j.journey_id} className="p-6 space-y-4">
              <div className="flex items-start justify-between gap-3 pb-4 border-b border-slate-100">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="font-mono text-xs font-bold bg-sky-600 text-white px-2.5 py-0.5 rounded-md">
                      {j.train_number}
                    </span>
                    <span className="text-xs font-bold text-slate-500 flex items-center gap-1">
                      <Calendar className="w-3.5 h-3.5" /> {j.journey_date}
                    </span>
                  </div>
                  <h3 className="font-extrabold text-slate-900 text-base">{j.train_name}</h3>
                </div>
                <ProvenanceBadge freshness={(j.provenance?.freshness as any) || "VERIFIED_SCHEDULE"} />
              </div>

              <div className="flex items-center justify-between text-xs bg-slate-50 p-3.5 rounded-xl border border-slate-200/80">
                <div>
                  <p className="font-bold text-slate-900">{j.boarding_station.station_name}</p>
                  <p className="font-mono text-sky-700 font-semibold">
                    {j.boarding_station.station_code} • {j.boarding_station.scheduled_departure || "--:--"}
                  </p>
                </div>
                <ArrowRight className="w-4 h-4 text-slate-400 rtl-flip shrink-0" />
                <div className="text-right">
                  <p className="font-bold text-slate-900">{j.destination_station.station_name}</p>
                  <p className="font-mono text-teal-700 font-semibold">
                    {j.destination_station.station_code} • {j.destination_station.scheduled_arrival || "--:--"}
                  </p>
                </div>
              </div>

              {(j.coach || j.berth) && (
                <p className="text-xs text-slate-600 font-medium">
                  Accommodation: <strong>Coach {j.coach || "N/A"}</strong> • <strong>Berth {j.berth || "N/A"}</strong>
                </p>
              )}

              <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100">
                <div className="flex items-center gap-2">
                  <Button
                    variant="primary"
                    size="sm"
                    leftIcon={<Radio className="w-3.5 h-3.5" />}
                    onClick={() => onSelectJourney?.(j)}
                  >
                    Track Live
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    leftIcon={<Globe2 className="w-3.5 h-3.5 text-orange-500" />}
                    onClick={() => onExploreDestination?.(j.destination_station.station_code)}
                  >
                    Destination
                  </Button>
                </div>

                <Button
                  variant="ghost"
                  size="sm"
                  isLoading={deletingId === j.journey_id}
                  onClick={() => handleDelete(j.journey_id)}
                  className="text-rose-600 hover:bg-rose-50"
                  leftIcon={<Trash2 className="w-3.5 h-3.5" />}
                >
                  Delete
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
