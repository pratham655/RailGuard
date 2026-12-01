"use client";

import React from "react";
import {
  LayoutDashboard,
  Search,
  CalendarPlus,
  Radio,
  Briefcase,
  Globe2,
  Landmark,
  Building2,
  Layers,
  Sparkles,
  Mic,
  Compass,
  ShieldAlert,
  UserX,
  HeartHandshake,
  BellRing,
  Bookmark,
  Bell,
  User,
  Settings,
  Languages,
  LogIn,
  LogOut,
  ChevronLeft,
  ChevronRight,
  Shield,
  X,
} from "lucide-react";
import { LANGUAGES, LanguageCode, useTranslation } from "@/lib/i18n";
import { useExtraTranslation } from "@/lib/i18n_extra";
import { useAuth } from "@/lib/auth";

export type NavTab =
  | "dashboard"
  | "discovery"
  | "planner"
  | "tracking"
  | "my_journeys"
  | "destinations"
  | "places"
  | "station"
  | "coach"
  | "station_assist"
  | "emergency"
  | "family"
  | "guardian"
  | "saved_places"
  | "notifications";

interface SidebarProps {
  activeTab: NavTab;
  onTabChange: (tab: NavTab) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  currentLanguage: LanguageCode;
  onLanguageChange: (lang: LanguageCode) => void;
  onOpenAssistant: () => void;
  onOpenVoice: () => void;
  onOpenSeatDispute: () => void;
  onOpenAuth: () => void;
  onOpenProfile: () => void;
}

interface SidebarNavItem {
  id: string;
  label: string;
  icon: React.ReactNode;
  onClick: () => void;
  isActive?: boolean;
  isDanger?: boolean;
}

export function Sidebar({
  activeTab,
  onTabChange,
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
  currentLanguage,
  onLanguageChange,
  onOpenAssistant,
  onOpenVoice,
  onOpenSeatDispute,
  onOpenAuth,
  onOpenProfile,
}: SidebarProps) {
  const { user, logout } = useAuth();
  const t = useTranslation(currentLanguage);
  const ex = useExtraTranslation(currentLanguage);

  const selectTab = (tab: NavTab) => {
    onTabChange(tab);
    onCloseMobile();
  };

  const groups: { title: string; items: SidebarNavItem[] }[] = [
    {
      title: ex.navMain,
      items: [
        {
          id: "dashboard",
          label: t.dashboard,
          icon: <LayoutDashboard className="w-4 h-4 shrink-0" />,
          onClick: () => selectTab("dashboard"),
          isActive: activeTab === "dashboard",
        },
        {
          id: "discovery",
          label: ex.discoverTrains,
          icon: <Search className="w-4 h-4 shrink-0" />,
          onClick: () => selectTab("discovery"),
          isActive: activeTab === "discovery",
        },
        {
          id: "planner",
          label: ex.planAJourney,
          icon: <CalendarPlus className="w-4 h-4 shrink-0" />,
          onClick: () => selectTab("planner"),
          isActive: activeTab === "planner",
        },
        {
          id: "tracking",
          label: t.liveTracking,
          icon: <Radio className="w-4 h-4 shrink-0 text-emerald-600" />,
          onClick: () => selectTab("tracking"),
          isActive: activeTab === "tracking",
        },
        {
          id: "my_journeys",
          label: ex.myJourneys,
          icon: <Briefcase className="w-4 h-4 shrink-0" />,
          onClick: () => selectTab("my_journeys"),
          isActive: activeTab === "my_journeys",
        },
      ],
    },
    {
      title: ex.navExplore,
      items: [
        {
          id: "destinations",
          label: ex.exploreDestinations,
          icon: <Globe2 className="w-4 h-4 shrink-0 text-orange-500" />,
          onClick: () => selectTab("destinations"),
          isActive: activeTab === "destinations",
        },
        {
          id: "places",
          label: ex.placesAttractions,
          icon: <Landmark className="w-4 h-4 shrink-0 text-amber-600" />,
          onClick: () => selectTab("places"),
          isActive: activeTab === "places",
        },
        {
          id: "station",
          label: ex.stationExplorer,
          icon: <Building2 className="w-4 h-4 shrink-0 text-sky-600" />,
          onClick: () => selectTab("station"),
          isActive: activeTab === "station",
        },
        {
          id: "coach",
          label: t.coachExplorer,
          icon: <Layers className="w-4 h-4 shrink-0 text-teal-600" />,
          onClick: () => selectTab("coach"),
          isActive: activeTab === "coach",
        },
      ],
    },
    {
      title: ex.navAssistance,
      items: [
        {
          id: "assistant",
          label: t.aiAssistant,
          icon: <Sparkles className="w-4 h-4 shrink-0 text-purple-600" />,
          onClick: () => {
            onOpenAssistant();
            onCloseMobile();
          },
        },
        {
          id: "voice",
          label: t.voiceAssistant,
          icon: <Mic className="w-4 h-4 shrink-0 text-teal-600" />,
          onClick: () => {
            onOpenVoice();
            onCloseMobile();
          },
        },
        {
          id: "station_assist",
          label: t.stationAssistant,
          icon: <Compass className="w-4 h-4 shrink-0 text-sky-600" />,
          onClick: () => selectTab("station_assist"),
          isActive: activeTab === "station_assist",
        },
        {
          id: "emergency",
          label: t.emergencySafety,
          icon: <ShieldAlert className="w-4 h-4 shrink-0 text-rose-600" />,
          onClick: () => selectTab("emergency"),
          isActive: activeTab === "emergency",
          isDanger: true,
        },
        {
          id: "seat_dispute",
          label: t.seatDispute,
          icon: <UserX className="w-4 h-4 shrink-0 text-amber-600" />,
          onClick: () => {
            onOpenSeatDispute();
            onCloseMobile();
          },
        },
      ],
    },
    {
      title: ex.navPersonal,
      items: [
        {
          id: "family",
          label: t.familyConnect,
          icon: <HeartHandshake className="w-4 h-4 shrink-0 text-teal-600" />,
          onClick: () => selectTab("family"),
          isActive: activeTab === "family",
        },
        {
          id: "guardian",
          label: t.journeyGuardian,
          icon: <BellRing className="w-4 h-4 shrink-0 text-sky-600" />,
          onClick: () => selectTab("guardian"),
          isActive: activeTab === "guardian",
        },
        {
          id: "saved_places",
          label: ex.savedPlaces,
          icon: <Bookmark className="w-4 h-4 shrink-0 text-orange-500" />,
          onClick: () => selectTab("saved_places"),
          isActive: activeTab === "saved_places",
        },
        {
          id: "notifications",
          label: t.notifications,
          icon: <Bell className="w-4 h-4 shrink-0 text-slate-600" />,
          onClick: () => selectTab("notifications"),
          isActive: activeTab === "notifications",
        },
      ],
    },
  ];

  const renderSidebarBody = (isMobileDrawer = false) => (
    <div className="flex flex-col h-full bg-white border-e border-slate-200/90 select-none">
      {/* Sidebar Top Brand & Collapse Toggle */}
      <div className="h-16 px-4 border-b border-slate-100 flex items-center justify-between shrink-0">
        {(!collapsed || isMobileDrawer) && (
          <button
            onClick={() => selectTab("dashboard")}
            className="flex items-center gap-2.5 text-left focus:outline-none"
          >
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-sky-600 to-teal-600 flex items-center justify-center text-white shadow-sm">
              <Shield className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <span className="font-extrabold text-base text-slate-900 tracking-tight">{t.appName}</span>
                <span className="text-[9px] uppercase font-bold bg-sky-100 text-sky-700 px-1.5 py-0.5 rounded-full">
                  Travel
                </span>
              </div>
              <p className="text-[10px] text-slate-500">Railway Intelligence</p>
            </div>
          </button>
        )}

        {collapsed && !isMobileDrawer && (
          <button
            onClick={() => selectTab("dashboard")}
            className="mx-auto w-9 h-9 rounded-xl bg-gradient-to-br from-sky-600 to-teal-600 flex items-center justify-center text-white shadow-sm"
            title={t.appName}
          >
            <Shield className="w-5 h-5" />
          </button>
        )}

        {isMobileDrawer ? (
          <button
            onClick={onCloseMobile}
            aria-label="Close Navigation Drawer"
            className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100"
          >
            <X className="w-5 h-5" />
          </button>
        ) : (
          <button
            onClick={onToggleCollapse}
            aria-label={collapsed ? ex.expandSidebar : ex.collapseSidebar}
            title={collapsed ? ex.expandSidebar : ex.collapseSidebar}
            className="hidden lg:flex p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors"
          >
            {collapsed ? <ChevronRight className="w-4 h-4 rtl-flip" /> : <ChevronLeft className="w-4 h-4 rtl-flip" />}
          </button>
        )}
      </div>

      {/* Scrollable Navigation Groups */}
      <nav aria-label="Primary Navigation" className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
        {groups.map((group) => (
          <div key={group.title} className="space-y-1">
            {(!collapsed || isMobileDrawer) && (
              <p className="px-3 pb-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
                {group.title}
              </p>
            )}
            {group.items.map((item) => (
              <button
                key={item.id}
                onClick={item.onClick}
                title={collapsed && !isMobileDrawer ? item.label : undefined}
                aria-current={item.isActive ? "page" : undefined}
                className={`w-full flex items-center gap-3 px-3 py-2 rounded-xl text-xs font-semibold transition-all ${
                  collapsed && !isMobileDrawer ? "justify-center px-2" : ""
                } ${
                  item.isActive
                    ? item.isDanger
                      ? "bg-rose-600 text-white shadow-sm"
                      : "bg-sky-50 text-sky-700 border border-sky-200/80 shadow-2xs font-bold"
                    : item.isDanger
                    ? "text-rose-600 hover:bg-rose-50"
                    : "text-slate-600 hover:text-slate-900 hover:bg-slate-100/70"
                }`}
              >
                <span className={item.isActive && item.isDanger ? "text-white" : ""}>{item.icon}</span>
                {(!collapsed || isMobileDrawer) && <span className="truncate">{item.label}</span>}
              </button>
            ))}
          </div>
        ))}
      </nav>

      {/* Bottom Profile, Settings, Language & Auth */}
      <div className="p-3 border-t border-slate-100 space-y-1.5 bg-slate-50/60 shrink-0">
        {(!collapsed || isMobileDrawer) && (
          <div className="px-2 py-1 flex items-center gap-2">
            <Languages className="w-3.5 h-3.5 text-sky-600 shrink-0" />
            <select
              aria-label={t.selectLanguage}
              value={currentLanguage}
              onChange={(e) => onLanguageChange(e.target.value as LanguageCode)}
              className="w-full text-xs font-medium bg-white border border-slate-200 rounded-lg px-2 py-1 text-slate-700 focus:outline-none focus:border-sky-500"
            >
              {LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.nativeName} ({l.name})
                </option>
              ))}
            </select>
          </div>
        )}

        {user ? (
          <>
            <button
              onClick={() => {
                onOpenProfile();
                onCloseMobile();
              }}
              title={ex.passengerProfile}
              className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-semibold text-slate-700 hover:bg-white hover:shadow-2xs transition-all ${
                collapsed && !isMobileDrawer ? "justify-center px-2" : ""
              }`}
            >
              <div className="w-6 h-6 rounded-full bg-sky-600 text-white flex items-center justify-center font-bold text-[11px] shrink-0">
                {user.display_name.charAt(0).toUpperCase()}
              </div>
              {(!collapsed || isMobileDrawer) && (
                <div className="min-w-0 text-left flex-1">
                  <p className="font-bold text-slate-900 truncate">{user.display_name}</p>
                  <p className="text-[10px] text-slate-500 truncate">{ex.accountSettings}</p>
                </div>
              )}
            </button>
            <button
              onClick={() => {
                logout();
                onCloseMobile();
              }}
              title={ex.signOut}
              className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-semibold text-slate-600 hover:text-rose-700 hover:bg-rose-50 transition-all ${
                collapsed && !isMobileDrawer ? "justify-center px-2" : ""
              }`}
            >
              <LogOut className="w-4 h-4 shrink-0" />
              {(!collapsed || isMobileDrawer) && <span>{ex.signOut}</span>}
            </button>
          </>
        ) : (
          <button
            onClick={() => {
              onOpenAuth();
              onCloseMobile();
            }}
            title={ex.signIn}
            className={`w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-xs font-bold bg-sky-600 hover:bg-sky-700 text-white shadow-xs transition-all ${
              collapsed && !isMobileDrawer ? "justify-center px-2" : "justify-center"
            }`}
          >
            <LogIn className="w-4 h-4 shrink-0" />
            {(!collapsed || isMobileDrawer) && <span>{ex.signIn}</span>}
          </button>
        )}
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Sticky Sidebar */}
      <aside
        className={`hidden lg:block shrink-0 sticky top-0 h-screen transition-all duration-200 z-30 ${
          collapsed ? "w-[74px]" : "w-64"
        }`}
      >
        {renderSidebarBody(false)}
      </aside>

      {/* Mobile Slide-Out Drawer */}
      {mobileOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex">
          <div
            className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative w-72 max-w-[85vw] h-full shadow-2xl z-10 animate-in slide-in-from-left duration-200">
            {renderSidebarBody(true)}
          </aside>
        </div>
      )}
    </>
  );
}
