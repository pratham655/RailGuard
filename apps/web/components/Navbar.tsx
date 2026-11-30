"use client";

import React, { useState } from "react";
import {
  Shield,
  ShieldAlert,
  Mic,
  Languages,
  UserX,
  Compass,
  Radio,
  Layers,
  Sparkles,
  Menu,
  X,
  Train,
  Check,
  ChevronDown,
} from "lucide-react";
import { LANGUAGES, LanguageCode, useTranslation } from "@/lib/i18n";

export type NavTab = "dashboard" | "discovery" | "tracking" | "coach" | "station" | "emergency";

interface NavbarProps {
  activeTab?: NavTab;
  onTabChange?: (tab: NavTab) => void;
  currentLanguage?: LanguageCode;
  onLanguageChange?: (lang: LanguageCode) => void;
  onOpenVoice?: () => void;
  onOpenSeatDispute?: () => void;
  onOpenAssistant?: () => void;
}

export function Navbar({
  activeTab = "dashboard",
  onTabChange,
  currentLanguage = "en",
  onLanguageChange,
  onOpenVoice,
  onOpenSeatDispute,
  onOpenAssistant,
}: NavbarProps) {
  const [langMenuOpen, setLangMenuOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const t = useTranslation(currentLanguage);

  const navItems: { tab: NavTab; label: string; icon: React.ReactNode; isDanger?: boolean }[] = [
    { tab: "dashboard", label: t.dashboard, icon: <Train className="w-4 h-4" /> },
    { tab: "discovery", label: t.searchTrains, icon: <Train className="w-4 h-4" /> },
    {
      tab: "tracking",
      label: t.liveTracking,
      icon: <Radio className="w-4 h-4 text-emerald-600 animate-pulse" />,
    },
    { tab: "coach", label: t.coachExplorer, icon: <Layers className="w-4 h-4 text-sky-600" /> },
    { tab: "station", label: t.stationAssistant, icon: <Compass className="w-4 h-4 text-amber-600" /> },
    {
      tab: "emergency",
      label: t.safetyCentre,
      icon: <ShieldAlert className="w-4 h-4 text-rose-600" />,
      isDanger: true,
    },
  ];

  const handleSelectTab = (tab: NavTab) => {
    onTabChange?.(tab);
    setMobileMenuOpen(false);
  };

  const handleSelectLanguage = (code: LanguageCode) => {
    onLanguageChange?.(code);
    setLangMenuOpen(false);
  };

  const currentLangMeta = LANGUAGES.find((l) => l.code === currentLanguage) || LANGUAGES[0];

  return (
    <>
      <header className="border-b border-slate-200/80 bg-white/95 backdrop-blur-md sticky top-0 z-40 shadow-xs">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-3">
          {/* Logo and Brand */}
          <div
            className="flex items-center gap-2.5 cursor-pointer shrink-0 select-none"
            onClick={() => handleSelectTab("dashboard")}
          >
            <div className="w-9 h-9 rounded-xl bg-sky-50 border border-sky-200 flex items-center justify-center text-sky-600 shadow-xs">
              <Shield className="w-5 h-5 text-sky-600" />
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <span className="font-extrabold text-base sm:text-lg text-slate-900 tracking-tight">RailGuard</span>
                <span className="text-[10px] uppercase font-bold bg-sky-100 text-sky-700 border border-sky-200 px-1.5 py-0.5 rounded-full">
                  Light
                </span>
              </div>
              <p className="text-[10px] text-slate-500 hidden sm:block">Journey Intelligence & Guardian</p>
            </div>
          </div>

          {/* Desktop Navigation Tabs */}
          <nav className="hidden lg:flex items-center gap-1 bg-slate-100/80 p-1 rounded-xl border border-slate-200/80 text-xs font-semibold">
            {navItems.map((item) => (
              <button
                key={item.tab}
                onClick={() => handleSelectTab(item.tab)}
                className={`px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 ${
                  activeTab === item.tab
                    ? item.isDanger
                      ? "bg-rose-600 text-white shadow-sm font-bold"
                      : "bg-white text-sky-700 shadow-xs font-bold border border-slate-200/60"
                    : item.isDanger
                    ? "text-rose-600 hover:bg-rose-50"
                    : "text-slate-600 hover:text-slate-900 hover:bg-white/60"
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            ))}
          </nav>

          {/* Quick Actions & Language Selector */}
          <div className="flex items-center gap-2">
            {/* AI Assistant Quick Pill */}
            <button
              onClick={onOpenAssistant}
              className="hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-purple-50 hover:bg-purple-100 border border-purple-200 text-purple-700 text-xs font-semibold transition-all shadow-xs"
              title="Open AI Railway Assistant"
            >
              <Sparkles className="w-3.5 h-3.5 text-purple-600" />
              <span>{t.aiAssistant}</span>
            </button>

            {/* Voice Assistant Pill */}
            <button
              onClick={onOpenVoice}
              className="hidden md:flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-teal-50 hover:bg-teal-100 border border-teal-200 text-teal-700 text-xs font-semibold transition-all shadow-xs"
              title="Activate Voice Assistant"
            >
              <Mic className="w-3.5 h-3.5 text-teal-600" />
              <span>{t.voiceAssistant}</span>
            </button>

            {/* Seat Dispute Report */}
            <button
              onClick={onOpenSeatDispute}
              className="hidden xl:flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-amber-50 hover:bg-amber-100 border border-amber-200 text-amber-800 text-xs font-semibold transition-all shadow-xs"
              title="Report Unauthorized Seat Occupation"
            >
              <UserX className="w-3.5 h-3.5 text-amber-600" />
              <span>{t.seatDispute}</span>
            </button>

            {/* 12-Language Switcher Dropdown */}
            <div className="relative">
              <button
                onClick={() => setLangMenuOpen(!langMenuOpen)}
                className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl bg-white hover:bg-slate-50 border border-slate-200 text-slate-700 text-xs font-medium transition-all shadow-xs"
                title="Select Interface Language"
              >
                <Languages className="w-4 h-4 text-sky-600" />
                <span className="font-bold text-slate-800">{currentLangMeta.nativeName}</span>
                <ChevronDown className="w-3 h-3 text-slate-400" />
              </button>

              {langMenuOpen && (
                <>
                  <div className="fixed inset-0 z-40" onClick={() => setLangMenuOpen(false)} />
                  <div className="absolute right-0 mt-2 w-56 rounded-2xl bg-white border border-slate-200 shadow-xl py-2 z-50 animate-in fade-in max-h-80 overflow-y-auto">
                    <div className="px-3 py-1.5 text-[11px] font-bold uppercase tracking-wider text-slate-400 border-b border-slate-100">
                      {t.selectLanguage}
                    </div>
                    {LANGUAGES.map((lang) => (
                      <button
                        key={lang.code}
                        onClick={() => handleSelectLanguage(lang.code)}
                        className={`w-full px-3 py-2 text-left text-xs flex items-center justify-between hover:bg-sky-50 transition-colors ${
                          currentLanguage === lang.code ? "bg-sky-50/80 font-bold text-sky-700" : "text-slate-700"
                        }`}
                      >
                        <div>
                          <span className="font-medium">{lang.nativeName}</span>
                          <span className="text-[11px] text-slate-400 ml-1.5 font-normal">({lang.name})</span>
                        </div>
                        {currentLanguage === lang.code && <Check className="w-3.5 h-3.5 text-sky-600" />}
                      </button>
                    ))}
                  </div>
                </>
              )}
            </div>

            {/* Mobile Hamburger Toggle */}
            <button
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="lg:hidden p-2 rounded-xl text-slate-600 hover:text-slate-900 hover:bg-slate-100 border border-slate-200 transition-colors"
              aria-label="Toggle Navigation Menu"
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Mobile Slide-Down Drawer */}
        {mobileMenuOpen && (
          <div className="lg:hidden border-t border-slate-200 bg-white/98 px-4 pt-3 pb-6 space-y-3 animate-in slide-in-from-top-2">
            <div className="grid grid-cols-2 gap-2 text-xs font-semibold">
              {navItems.map((item) => (
                <button
                  key={item.tab}
                  onClick={() => handleSelectTab(item.tab)}
                  className={`p-3 rounded-xl flex items-center gap-2 border transition-all text-left ${
                    activeTab === item.tab
                      ? item.isDanger
                        ? "bg-rose-50 border-rose-300 text-rose-700 font-bold"
                        : "bg-sky-50 border-sky-300 text-sky-800 font-bold"
                      : "bg-white border-slate-200 text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  {item.icon}
                  <span className="truncate">{item.label}</span>
                </button>
              ))}
            </div>

            {/* Quick Action Mobile Shortcuts */}
            <div className="pt-2 border-t border-slate-100 flex flex-wrap gap-2 text-xs">
              <button
                onClick={() => {
                  onOpenAssistant?.();
                  setMobileMenuOpen(false);
                }}
                className="flex-1 py-2 px-3 rounded-xl bg-purple-50 border border-purple-200 text-purple-700 font-semibold flex items-center justify-center gap-1.5"
              >
                <Sparkles className="w-3.5 h-3.5 text-purple-600" />
                <span>{t.aiAssistant}</span>
              </button>
              <button
                onClick={() => {
                  onOpenVoice?.();
                  setMobileMenuOpen(false);
                }}
                className="flex-1 py-2 px-3 rounded-xl bg-teal-50 border border-teal-200 text-teal-700 font-semibold flex items-center justify-center gap-1.5"
              >
                <Mic className="w-3.5 h-3.5 text-teal-600" />
                <span>{t.voiceAssistant}</span>
              </button>
              <button
                onClick={() => {
                  onOpenSeatDispute?.();
                  setMobileMenuOpen(false);
                }}
                className="w-full py-2 px-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 font-semibold flex items-center justify-center gap-1.5"
              >
                <UserX className="w-3.5 h-3.5 text-amber-600" />
                <span>{t.seatDispute}</span>
              </button>
            </div>
          </div>
        )}
      </header>

      {/* Thumb-friendly Mobile Bottom Bar for Rapid Navigation */}
      <div className="lg:hidden fixed bottom-0 left-0 right-0 z-30 bg-white/95 backdrop-blur-md border-t border-slate-200/80 px-2 py-1.5 flex items-center justify-around shadow-lg">
        {navItems.map((item) => (
          <button
            key={item.tab}
            onClick={() => handleSelectTab(item.tab)}
            className={`flex flex-col items-center justify-center py-1 px-2 rounded-xl transition-all ${
              activeTab === item.tab
                ? item.isDanger
                  ? "text-rose-600 font-bold"
                  : "text-sky-600 font-bold"
                : "text-slate-400 hover:text-slate-600"
            }`}
          >
            <div className={`p-1 rounded-lg ${activeTab === item.tab ? "bg-sky-50" : ""}`}>
              {item.icon}
            </div>
            <span className="text-[10px] mt-0.5 tracking-tight truncate max-w-[64px]">
              {item.label}
            </span>
          </button>
        ))}
      </div>
    </>
  );
}
