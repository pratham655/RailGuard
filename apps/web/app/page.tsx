"use client";

import React, { useState, useEffect } from "react";
import { Navbar, NavTab } from "@/components/Navbar";
import { JourneyDashboard, JourneyData } from "@/components/JourneyDashboard";
import { TrainDiscovery } from "@/components/TrainDiscovery";
import { LiveTrackingView } from "@/components/LiveTrackingView";
import { CoachExplorer } from "@/components/CoachExplorer";
import { StationAssistant } from "@/components/StationAssistant";
import { EmergencyCentre } from "@/components/EmergencyCentre";
import { SeatDisputeModal } from "@/components/SeatDisputeModal";
import { VoiceAssistantModal } from "@/components/VoiceAssistantModal";
import { AssistantChatModal } from "@/components/AssistantChatModal";
import {
  LanguageCode,
  useTranslation,
  getPersistedLanguage,
  persistLanguage,
} from "@/lib/i18n";
import { JourneyResponse } from "@/lib/api";

export default function Home() {
  const [activeTab, setActiveTab] = useState<NavTab>("dashboard");
  const [activeLanguage, setActiveLanguage] = useState<LanguageCode>("en");
  const [isSeatDisputeOpen, setIsSeatDisputeOpen] = useState(false);
  const [isVoiceOpen, setIsVoiceOpen] = useState(false);
  const [isAssistantOpen, setIsAssistantOpen] = useState(false);
  const [activeJourney, setActiveJourney] = useState<JourneyData | undefined>(undefined);

  // Restore persisted language on mount
  useEffect(() => {
    const saved = getPersistedLanguage();
    if (saved) {
      setActiveLanguage(saved);
      persistLanguage(saved);
    }
  }, []);

  const handleLanguageChange = (code: LanguageCode) => {
    setActiveLanguage(code);
    persistLanguage(code);
  };

  const t = useTranslation(activeLanguage);

  const handleJourneyCreated = (created: JourneyResponse) => {
    const formattedJourney: JourneyData = {
      trainNumber: created.train_number,
      trainName: created.train_name,
      originStation: {
        code: created.boarding_station.station_code,
        name: created.boarding_station.station_name,
      },
      destinationStation: {
        code: created.destination_station.station_code,
        name: created.destination_station.station_name,
      },
      nextStation: {
        code: created.boarding_station.station_code,
        name: created.boarding_station.station_name,
        eta: created.boarding_station.scheduled_departure || "Now",
        distanceKm: 0,
      },
      currentDelayMinutes: created.current_delay_minutes || 0,
      destinationEta: created.destination_station.scheduled_arrival || "08:33 (Tomorrow)",
      countdown: { hours: 14, minutes: 20 },
      alarmsArmed: true,
      activeAlarmStage: "45m & 10m Station Wake-up Armed",
      familyShareActive: false,
      familyShareExpiry: null,
      coach: created.coach || "B4",
      berth: created.berth || "34",
      dataFreshness: "VERIFIED_SCHEDULE",
      providerSource: `${created.provenance.provider_id}`,
      isDemo: false,
    };

    setActiveJourney(formattedJourney);
    setActiveTab("dashboard");
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-800 flex flex-col selection:bg-sky-600 selection:text-white">
      {/* Light Theme Navigation Header */}
      <Navbar
        activeTab={activeTab}
        onTabChange={setActiveTab}
        currentLanguage={activeLanguage}
        onLanguageChange={handleLanguageChange}
        onOpenVoice={() => setIsVoiceOpen(true)}
        onOpenSeatDispute={() => setIsSeatDisputeOpen(true)}
        onOpenAssistant={() => setIsAssistantOpen(true)}
      />

      {/* Main Responsive Content Area */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 pb-24 lg:pb-12">
        {activeTab === "dashboard" && (
          <JourneyDashboard
            initialData={activeJourney}
            currentLanguage={activeLanguage}
            onNavigateTab={setActiveTab}
            onOpenAssistant={() => setIsAssistantOpen(true)}
          />
        )}

        {activeTab === "discovery" && (
          <TrainDiscovery onJourneyCreated={handleJourneyCreated} />
        )}

        {activeTab === "tracking" && (
          <LiveTrackingView
            trainNumber={activeJourney?.trainNumber || "12951"}
            trainName={activeJourney?.trainName || "New Delhi Tejas Rajdhani Express"}
            currentLanguage={activeLanguage}
            onShareClick={() => setActiveTab("dashboard")}
          />
        )}

        {activeTab === "coach" && (
          <CoachExplorer
            coachCode={activeJourney?.coach || "B4"}
            assignedBerth={activeJourney?.berth ? parseInt(activeJourney.berth) : 34}
            trainName={activeJourney?.trainName || "New Delhi Tejas Rajdhani Express"}
          />
        )}

        {activeTab === "station" && (
          <StationAssistant defaultStationCode={activeJourney?.destinationStation.code || "NDLS"} />
        )}

        {activeTab === "emergency" && (
          <EmergencyCentre
            activeLanguage={activeLanguage}
            onOpenSeatDispute={() => setIsSeatDisputeOpen(true)}
          />
        )}
      </main>

      {/* Modals & Dialogs */}
      <VoiceAssistantModal
        isOpen={isVoiceOpen}
        onClose={() => setIsVoiceOpen(false)}
        activeLanguage={activeLanguage}
      />

      <SeatDisputeModal
        isOpen={isSeatDisputeOpen}
        onClose={() => setIsSeatDisputeOpen(false)}
        activeLanguage={activeLanguage}
        trainNumber={activeJourney?.trainNumber || "12951"}
        pnrNumber={activeJourney?.pnr}
      />

      <AssistantChatModal
        isOpen={isAssistantOpen}
        onClose={() => setIsAssistantOpen(false)}
      />
    </div>
  );
}
