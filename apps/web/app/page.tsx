"use client";

import React, { useState, useEffect } from "react";
import { Sidebar, NavTab } from "@/components/Sidebar";
import { Navbar } from "@/components/Navbar";
import { JourneyDashboard, JourneyData } from "@/components/JourneyDashboard";
import { TrainDiscovery } from "@/components/TrainDiscovery";
import { LiveTrackingView } from "@/components/LiveTrackingView";
import { CoachExplorer } from "@/components/CoachExplorer";
import { StationAssistant } from "@/components/StationAssistant";
import { EmergencyCentre } from "@/components/EmergencyCentre";
import { DestinationExplorer, SavedPlaceRecord } from "@/components/DestinationExplorer";
import { MyJourneysView } from "@/components/MyJourneysView";
import {
  FamilyConnectView,
  JourneyGuardianView,
  SavedPlacesView,
  NotificationsView,
} from "@/components/PersonalHubViews";
import { SeatDisputeModal } from "@/components/SeatDisputeModal";
import { VoiceAssistantModal } from "@/components/VoiceAssistantModal";
import { AssistantChatModal } from "@/components/AssistantChatModal";
import { AuthModal } from "@/components/AuthModal";
import { UserProfileModal } from "@/components/UserProfileModal";
import { AuthProvider, useAuth } from "@/lib/auth";
import {
  LanguageCode,
  getPersistedLanguage,
  persistLanguage,
} from "@/lib/i18n";
import {
  JourneyResponse,
  listSavedPlaces,
  removeSavedPlaceApi,
  savePlaceApi,
} from "@/lib/api";

function RailGuardMainContent() {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState<NavTab>("dashboard");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);
  const [activeLanguage, setActiveLanguage] = useState<LanguageCode>("en");

  // Modal states
  const [isSeatDisputeOpen, setIsSeatDisputeOpen] = useState(false);
  const [isVoiceOpen, setIsVoiceOpen] = useState(false);
  const [isAssistantOpen, setIsAssistantOpen] = useState(false);
  const [isAuthOpen, setIsAuthOpen] = useState(false);
  const [isProfileOpen, setIsProfileOpen] = useState(false);

  // Journey & Discovery shared navigation context
  const [activeJourney, setActiveJourney] = useState<JourneyData | null>(null);
  const [searchSeed, setSearchSeed] = useState<{ q?: string; from?: string; to?: string }>({});
  const [destinationStationCode, setDestinationStationCode] = useState<string>("MYS");
  const [savedPlaces, setSavedPlaces] = useState<SavedPlaceRecord[]>([]);

  // Restore persisted language or sync with authenticated profile
  useEffect(() => {
    if (user?.preferred_language) {
      const code = user.preferred_language as LanguageCode;
      setActiveLanguage(code);
      persistLanguage(code);
    } else {
      const saved = getPersistedLanguage();
      if (saved) {
        setActiveLanguage(saved);
        persistLanguage(saved);
      }
    }
  }, [user]);

  // Load saved places per passenger profile / guest session
  useEffect(() => {
    let active = true;
    if (user?.user_id) {
      listSavedPlaces().then((remote) => {
        if (active) {
          setSavedPlaces(
            remote.map((r) => ({
              ...r,
              city: r.city || r.station_code,
              summary: r.summary ?? undefined,
              saved_at_utc: r.saved_at_utc || new Date().toISOString(),
            }))
          );
        }
      });
      return () => {
        active = false;
      };
    }
    if (typeof window === "undefined") return;
    const key = "railguard_saved_places_guest";
    try {
      const raw = localStorage.getItem(key);
      setSavedPlaces(raw ? JSON.parse(raw) : []);
    } catch {
      setSavedPlaces([]);
    }
  }, [user?.user_id]);

  const handleToggleSavePlace = (place: SavedPlaceRecord) => {
    setSavedPlaces((prev) => {
      const exists = prev.some((p) => p.id === place.id);
      const next = exists ? prev.filter((p) => p.id !== place.id) : [place, ...prev];
      if (user?.user_id) {
        if (exists) void removeSavedPlaceApi(place.id);
        else void savePlaceApi(place);
      } else if (typeof window !== "undefined") {
        localStorage.setItem("railguard_saved_places_guest", JSON.stringify(next));
      }
      return next;
    });
  };

  const handleLanguageChange = (code: LanguageCode) => {
    setActiveLanguage(code);
    persistLanguage(code);
  };

  const handleJourneyActivated = (created: JourneyResponse) => {
    const formatted: JourneyData = {
      journeyId: created.journey_id,
      trainNumber: created.train_number,
      trainName: created.train_name,
      originStation: {
        code: created.boarding_station.station_code,
        name: created.boarding_station.station_name,
        scheduledTime: created.boarding_station.scheduled_departure || "--:--",
      },
      destinationStation: {
        code: created.destination_station.station_code,
        name: created.destination_station.station_name,
        scheduledTime: created.destination_station.scheduled_arrival || "--:--",
      },
      nextStation: {
        code: created.boarding_station.station_code,
        name: created.boarding_station.station_name,
        eta: created.boarding_station.scheduled_departure || "Scheduled",
        distanceKm: 0,
      },
      currentDelayMinutes: created.current_delay_minutes || 0,
      destinationEta: created.destination_station.scheduled_arrival || "Scheduled",
      journeyDate: created.journey_date,
      countdown: { hours: 14, minutes: 20 },
      alarmsArmed: true,
      activeAlarmStage: "45m & 15m Station Wake-up Armed",
      familyShareActive: false,
      familyShareExpiry: null,
      coach: created.coach,
      berth: created.berth,
      dataFreshness: (created.provenance?.freshness as any) || "VERIFIED_SCHEDULE",
      providerSource: created.provenance?.provider_id || "Verified Schedule",
      isDemo: false,
    };

    setActiveJourney(formatted);
    setDestinationStationCode(created.destination_station.station_code);
    setActiveTab("dashboard");
  };

  const handleExploreDestination = (code: string) => {
    setDestinationStationCode(code);
    setActiveTab("destinations");
  };

  return (
    <div
      dir={activeLanguage === "ur" ? "rtl" : "ltr"}
      className="min-h-screen bg-[#f8fafc] text-slate-900 flex selection:bg-sky-600 selection:text-white"
    >
      {/* Left Collapsible Sidebar + Mobile Slide-Out Drawer */}
      <Sidebar
        activeTab={activeTab}
        onTabChange={setActiveTab}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((c) => !c)}
        mobileOpen={mobileDrawerOpen}
        onCloseMobile={() => setMobileDrawerOpen(false)}
        currentLanguage={activeLanguage}
        onLanguageChange={handleLanguageChange}
        onOpenAssistant={() => setIsAssistantOpen(true)}
        onOpenVoice={() => setIsVoiceOpen(true)}
        onOpenSeatDispute={() => setIsSeatDisputeOpen(true)}
        onOpenAuth={() => setIsAuthOpen(true)}
        onOpenProfile={() => setIsProfileOpen(true)}
      />

      {/* Right Main Workspace */}
      <div className="flex-1 min-w-0 flex flex-col">
        {/* Minimal Top Header */}
        <Navbar
          activeTab={activeTab}
          onTabChange={setActiveTab}
          onToggleMobileDrawer={() => setMobileDrawerOpen(true)}
          onQuickSearch={(q) => {
            setSearchSeed({ q });
            setActiveTab("discovery");
          }}
          activeJourneyLabel={
            activeJourney
              ? `${activeJourney.trainNumber} • ${activeJourney.originStation.code} → ${activeJourney.destinationStation.code}`
              : undefined
          }
          currentLanguage={activeLanguage}
          onLanguageChange={handleLanguageChange}
          onOpenAuth={() => setIsAuthOpen(true)}
          onOpenProfile={() => setIsProfileOpen(true)}
          notificationCount={activeJourney ? 1 : 0}
        />

        {/* Dynamic Page Canvas */}
        <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 pb-16">
          {activeTab === "dashboard" && (
            <JourneyDashboard
              initialData={activeJourney}
              currentLanguage={activeLanguage}
              onNavigateTab={setActiveTab}
              onSearchTrains={({ fromCode, toCode }) => {
                setSearchSeed({ from: fromCode, to: toCode });
                setActiveTab("discovery");
              }}
              onExploreDestination={handleExploreDestination}
              onOpenAssistant={() => setIsAssistantOpen(true)}
              onOpenAuth={() => setIsAuthOpen(true)}
            />
          )}

          {(activeTab === "discovery" || activeTab === "planner") && (
            <TrainDiscovery
              currentLanguage={activeLanguage}
              initialQuery={searchSeed.q}
              initialFromStation={searchSeed.from}
              initialToStation={searchSeed.to}
              mode={activeTab === "planner" ? "planner" : "discovery"}
              onJourneyCreated={handleJourneyActivated}
              onExploreDestination={handleExploreDestination}
              onOpenAuth={() => setIsAuthOpen(true)}
            />
          )}

          {activeTab === "tracking" && (
            <LiveTrackingView
              trainNumber={activeJourney?.trainNumber || "12951"}
              trainName={activeJourney?.trainName || "New Delhi Tejas Rajdhani Express"}
              currentLanguage={activeLanguage}
              onShareClick={() => setActiveTab("family")}
            />
          )}

          {activeTab === "my_journeys" && (
            <MyJourneysView
              currentLanguage={activeLanguage}
              onSelectJourney={handleJourneyActivated}
              onPlanNewJourney={() => setActiveTab("planner")}
              onExploreDestination={handleExploreDestination}
              onOpenAuth={() => setIsAuthOpen(true)}
            />
          )}

          {(activeTab === "destinations" || activeTab === "places") && (
            <DestinationExplorer
              initialStationCode={activeJourney?.destinationStation.code || destinationStationCode}
              currentLanguage={activeLanguage}
              focusSection={activeTab === "places" ? "places" : "overview"}
              savedPlaces={savedPlaces}
              onToggleSavePlace={handleToggleSavePlace}
              onPlanJourneyTo={(code) => {
                setSearchSeed({ to: code });
                setActiveTab("discovery");
              }}
            />
          )}

          {(activeTab === "station" || activeTab === "station_assist") && (
            <StationAssistant
              stationCode={activeJourney?.destinationStation.code || destinationStationCode || "NDLS"}
              onExploreDestination={handleExploreDestination}
            />
          )}

          {activeTab === "coach" && (
            <CoachExplorer
              coachNumber={activeJourney?.coach || "B4"}
              myBerthNumber={activeJourney?.berth ? parseInt(activeJourney.berth) || 34 : 34}
            />
          )}

          {activeTab === "emergency" && (
            <EmergencyCentre
              currentLanguage={activeLanguage}
              onOpenSeatDispute={() => setIsSeatDisputeOpen(true)}
              trainNumber={activeJourney?.trainNumber}
              coach={activeJourney?.coach}
              berth={activeJourney?.berth}
            />
          )}

          {activeTab === "family" && (
            <FamilyConnectView
              activeJourneyId={activeJourney?.journeyId}
              currentLanguage={activeLanguage}
              onOpenAuth={() => setIsAuthOpen(true)}
            />
          )}

          {activeTab === "guardian" && (
            <JourneyGuardianView
              activeJourneyId={activeJourney?.journeyId}
              currentDelayMinutes={activeJourney?.currentDelayMinutes ?? 0}
              currentLanguage={activeLanguage}
              onOpenAuth={() => setIsAuthOpen(true)}
            />
          )}

          {activeTab === "saved_places" && (
            <SavedPlacesView
              places={savedPlaces}
              onRemovePlace={(id) => {
                setSavedPlaces((prev) => prev.filter((p) => p.id !== id));
                if (user?.user_id) {
                  void removeSavedPlaceApi(id);
                } else if (typeof window !== "undefined") {
                  const next = savedPlaces.filter((p) => p.id !== id);
                  localStorage.setItem("railguard_saved_places_guest", JSON.stringify(next));
                }
              }}
              onExplorePlace={handleExploreDestination}
              onBrowseDestinations={() => setActiveTab("destinations")}
            />
          )}

          {activeTab === "notifications" && (
            <NotificationsView
              onOpenProfile={() => setIsProfileOpen(true)}
              onOpenAuth={() => setIsAuthOpen(true)}
            />
          )}
        </main>
      </div>

      {/* Modals & Dialogs */}
      <VoiceAssistantModal
        isOpen={isVoiceOpen}
        onClose={() => setIsVoiceOpen(false)}
        currentLanguage={activeLanguage}
        activeTrainNumber={activeJourney?.trainNumber}
      />

      <SeatDisputeModal
        isOpen={isSeatDisputeOpen}
        onClose={() => setIsSeatDisputeOpen(false)}
        trainNumber={activeJourney?.trainNumber}
        coach={activeJourney?.coach}
        berth={activeJourney?.berth}
      />

      <AssistantChatModal
        isOpen={isAssistantOpen}
        onClose={() => setIsAssistantOpen(false)}
        activeTrainNumber={activeJourney?.trainNumber}
        currentLanguage={activeLanguage}
      />

      <AuthModal
        isOpen={isAuthOpen}
        onClose={() => setIsAuthOpen(false)}
      />

      <UserProfileModal
        isOpen={isProfileOpen}
        onClose={() => setIsProfileOpen(false)}
        onLanguageChanged={handleLanguageChange}
      />
    </div>
  );
}

export default function Home() {
  return (
    <AuthProvider>
      <RailGuardMainContent />
    </AuthProvider>
  );
}
