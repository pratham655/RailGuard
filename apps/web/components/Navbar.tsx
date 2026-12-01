"use client";

import React, { useState } from "react";
import {
  Shield,
  Languages,
  User,
  Menu,
  Search,
  Bell,
  Check,
  ChevronDown,
  Train,
} from "lucide-react";
import { LANGUAGES, LanguageCode, useTranslation } from "@/lib/i18n";
import { useExtraTranslation } from "@/lib/i18n_extra";
import { useAuth } from "@/lib/auth";
import { NavTab } from "./Sidebar";

export type { NavTab };

interface NavbarProps {
  activeTab?: NavTab;
  onTabChange?: (tab: NavTab) => void;
  onToggleMobileDrawer?: () => void;
  onQuickSearch?: (query: string) => void;
  activeJourneyLabel?: string;
  currentLanguage?: LanguageCode;
  onLanguageChange?: (lang: LanguageCode) => void;
  onOpenAuth?: () => void;
  onOpenProfile?: () => void;
  notificationCount?: number;
}

export function Navbar({
  onTabChange,
  onToggleMobileDrawer,
  onQuickSearch,
  activeJourneyLabel,
  currentLanguage = "en",
  onLanguageChange,
  onOpenAuth,
  onOpenProfile,
  notificationCount = 0,
}: NavbarProps) {
  const { user } = useAuth();
  const [langMenuOpen, setLangMenuOpen] = useState(false);
  const [headerQuery, setHeaderQuery] = useState("");
  const t = useTranslation(currentLanguage);
  const ex = useExtraTranslation(currentLanguage);

  const handleSelectLanguage = (code: LanguageCode) => {
    onLanguageChange?.(code);
    setLangMenuOpen(false);
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!headerQuery.trim()) return;
    onQuickSearch?.(headerQuery.trim());
    setHeaderQuery("");
  };

  const currentLangMeta = LANGUAGES.find((l) => l.code === currentLanguage) || LANGUAGES[0];

  return (
    <header className="border-b border-slate-200/80 bg-white/95 backdrop-blur-md sticky top-0 z-30 h-16 px-4 sm:px-6 flex items-center justify-between gap-3">
      {/* Left: Mobile Drawer Button + Mobile Brand / Active Journey Context */}
      <div className="flex items-center gap-3 min-w-0">
        <button
          onClick={onToggleMobileDrawer}
          aria-label="Open Navigation Menu"
          className="lg:hidden p-2 rounded-xl text-slate-600 hover:text-slate-900 hover:bg-slate-100 border border-slate-200 transition-colors"
        >
          <Menu className="w-5 h-5" />
        </button>

        <div
          onClick={() => onTabChange?.("dashboard")}
          className="flex lg:hidden items-center gap-2 cursor-pointer shrink-0"
        >
          <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-sky-600 to-teal-600 flex items-center justify-center text-white shadow-xs">
            <Shield className="w-4 h-4" />
          </div>
          <span className="font-extrabold text-base text-slate-900 tracking-tight">{t.appName}</span>
        </div>

        {/* Current Journey Context Pill (Desktop) */}
        {activeJourneyLabel ? (
          <button
            onClick={() => onTabChange?.("tracking")}
            className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-full bg-sky-50 border border-sky-200 text-sky-800 text-xs font-semibold hover:bg-sky-100 transition-colors max-w-xs truncate"
            title="Inspect Active Journey"
          >
            <Train className="w-3.5 h-3.5 text-sky-600 shrink-0" />
            <span className="truncate">{activeJourneyLabel}</span>
          </button>
        ) : (
          <span className="hidden xl:inline-flex items-center gap-1.5 text-xs text-slate-500 font-medium">
            <span className="w-2 h-2 rounded-full bg-emerald-500" />
            Indian Railways Intelligence
          </span>
        )}
      </div>

      {/* Center: Clean Quick Search */}
      <form onSubmit={handleSearchSubmit} className="hidden sm:flex flex-1 max-w-sm">
        <div className="relative w-full">
          <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={headerQuery}
            onChange={(e) => setHeaderQuery(e.target.value)}
            placeholder={t.searchPlaceholder}
            aria-label={t.searchTrains}
            className="w-full pl-9 pr-3 py-1.5 rounded-full bg-slate-100/80 hover:bg-slate-100 focus:bg-white border border-slate-200 text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:border-sky-500 focus:ring-2 focus:ring-sky-100 transition-all"
          />
        </div>
      </form>

      {/* Right: Notifications, Language Switcher, Profile / Sign In */}
      <div className="flex items-center gap-2 shrink-0">
        <button
          onClick={() => onTabChange?.("notifications")}
          className="relative p-2 rounded-xl bg-white hover:bg-slate-50 border border-slate-200 text-slate-600 hover:text-slate-900 transition-colors"
          aria-label={t.notifications}
          title={t.notifications}
        >
          <Bell className="w-4 h-4" />
          {notificationCount > 0 && (
            <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-orange-500 text-white text-[10px] font-bold flex items-center justify-center">
              {notificationCount}
            </span>
          )}
        </button>

        {/* 12-Language Switcher Dropdown */}
        <div className="relative">
          <button
            onClick={() => setLangMenuOpen(!langMenuOpen)}
            className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl bg-white hover:bg-slate-50 border border-slate-200 text-slate-700 text-xs font-medium transition-all"
            title={t.selectLanguage}
            aria-label={t.selectLanguage}
          >
            <Languages className="w-4 h-4 text-sky-600" />
            <span className="font-bold text-slate-800 hidden xs:inline">{currentLangMeta.nativeName}</span>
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

        {/* Passenger Account / Sign-In Button */}
        {user ? (
          <button
            onClick={onOpenProfile}
            className="flex items-center gap-2 px-2.5 py-1.5 rounded-xl bg-sky-50 hover:bg-sky-100 border border-sky-200 text-sky-800 text-xs font-semibold transition-all"
            title={ex.passengerProfile}
          >
            <div className="w-5 h-5 rounded-full bg-sky-600 text-white flex items-center justify-center font-bold text-[10px]">
              {user.display_name.charAt(0).toUpperCase()}
            </div>
            <span className="hidden sm:inline font-bold">{user.display_name.split(" ")[0]}</span>
          </button>
        ) : (
          <button
            onClick={onOpenAuth}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-sky-600 hover:bg-sky-700 text-white text-xs font-semibold transition-all shadow-xs"
            title={ex.signIn}
          >
            <User className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">{ex.signIn}</span>
          </button>
        )}
      </div>
    </header>
  );
}
