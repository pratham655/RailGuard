"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  HeartHandshake,
  Share2,
  Copy,
  Check,
  XCircle,
  BellRing,
  Bookmark,
  Bell,
  Trash2,
  ExternalLink,
  LogIn,
  Loader2,
  Shield,
  RefreshCw,
} from "lucide-react";
import {
  FamilyShareResponse,
  DynamicAlertReschedule,
  listFamilyShares,
  createFamilyShare,
  revokeFamilyShare,
  recalculateJourneyAlerts,
} from "@/lib/api";
import { LanguageCode } from "@/lib/i18n";
import { useExtraTranslation } from "@/lib/i18n_extra";
import { useOptionalAuth } from "@/lib/auth";
import { Card } from "./ui/Card";
import { Button } from "./ui/Button";
import { SavedPlaceRecord } from "./DestinationExplorer";

// ---------------------------------------------------------------------------
// 1. Family Connect Management View (Auth Required for Creation & Revocation)
// ---------------------------------------------------------------------------

interface FamilyConnectViewProps {
  activeJourneyId?: string;
  currentLanguage?: LanguageCode;
  onOpenAuth?: () => void;
}

export function FamilyConnectView({
  activeJourneyId,
  currentLanguage = "en",
  onOpenAuth,
}: FamilyConnectViewProps) {
  const auth = useOptionalAuth();
  const ex = useExtraTranslation(currentLanguage);
  const [shares, setShares] = useState<FamilyShareResponse[]>([]);
  const [recipientLabel, setRecipientLabel] = useState("Family Group");
  const [durationHours, setDurationHours] = useState(24);
  const [isLoading, setIsLoading] = useState(false);
  const [isCreating, setIsCreating] = useState(false);
  const [copiedToken, setCopiedToken] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadShares = async () => {
    if (!auth?.isAuthenticated) return;
    setIsLoading(true);
    try {
      const res = await listFamilyShares();
      setShares(res);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadShares();
  }, [auth?.isAuthenticated]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsCreating(true);
    setErrorMsg(null);
    try {
      const created = await createFamilyShare(activeJourneyId || "journey_personal_active", durationHours, recipientLabel);
      setShares((prev) => [created, ...prev]);
    } catch (err: any) {
      setErrorMsg(err?.message || "Failed to generate share link");
    } finally {
      setIsCreating(false);
    }
  };

  const handleRevoke = async (token: string) => {
    await revokeFamilyShare(token);
    setShares((prev) => prev.map((s) => (s.share_token === token ? { ...s, is_revoked: true } : s)));
  };

  const copyShareUrl = (share: FamilyShareResponse) => {
    const origin = typeof window !== "undefined" ? window.location.origin : "";
    const url = share.shareable_url || `${origin}/share/${share.share_token}`;
    navigator.clipboard?.writeText(url);
    setCopiedToken(share.share_token);
    setTimeout(() => setCopiedToken(null), 2000);
  };

  if (!auth?.isAuthenticated) {
    return (
      <Card variant="accent" className="p-8 sm:p-10 text-center max-w-xl mx-auto space-y-4">
        <div className="w-14 h-14 rounded-2xl bg-teal-50 text-teal-600 border border-teal-200 flex items-center justify-center mx-auto">
          <HeartHandshake className="w-7 h-7" />
        </div>
        <h2 className="text-xl font-extrabold text-slate-900">Family Connect</h2>
        <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
          Sign in to create or revoke tokenized family tracking links. Recipients opening your link never need an account and never see PNR, coach, or berth information.
        </p>
        <Button variant="primary" size="md" leftIcon={<LogIn className="w-4 h-4" />} onClick={onOpenAuth}>
          {ex.signIn}
        </Button>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <Card variant="accent" className="p-6 sm:p-8 space-y-4">
        <div className="flex items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-xs font-bold text-teal-700 uppercase tracking-wider mb-1">
              <HeartHandshake className="w-4 h-4" /> Consent-Based Live Sharing
            </div>
            <h1 className="text-2xl font-extrabold text-slate-900">Family Connect Sessions</h1>
            <p className="text-xs sm:text-sm text-slate-600 mt-1">
              Generate time-limited public links (`/share/[token]`). Recipients do not need an account. Coach, PNR, and berth details are strictly masked.
            </p>
          </div>
        </div>

        <form onSubmit={handleCreate} className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2">
          <input
            type="text"
            value={recipientLabel}
            onChange={(e) => setRecipientLabel(e.target.value)}
            placeholder="Recipient label (e.g. Parents)"
            className="px-3.5 py-2.5 rounded-xl bg-white border border-slate-300 text-xs text-slate-900"
          />
          <select
            value={durationHours}
            onChange={(e) => setDurationHours(Number(e.target.value))}
            className="px-3.5 py-2.5 rounded-xl bg-white border border-slate-300 text-xs text-slate-900"
          >
            <option value={6}>Valid for 6 hours</option>
            <option value={12}>Valid for 12 hours</option>
            <option value={24}>Valid for 24 hours</option>
            <option value={48}>Valid for 48 hours</option>
          </select>
          <Button type="submit" variant="teal" isLoading={isCreating} leftIcon={<Share2 className="w-4 h-4" />}>
            Generate Share Link
          </Button>
        </form>
        {errorMsg && <p className="text-xs text-rose-600 font-medium">{errorMsg}</p>}
      </Card>

      {isLoading ? (
        <div className="py-10 flex justify-center">
          <Loader2 className="w-6 h-6 animate-spin text-teal-600" />
        </div>
      ) : shares.length === 0 ? (
        <Card className="p-8 text-center text-xs text-slate-500">
          No Family Connect links created yet. Use the form above to generate an ephemeral share link.
        </Card>
      ) : (
        <div className="space-y-3">
          {shares.map((s) => (
            <Card key={s.share_token} className="p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-slate-900 text-sm">
                    {s.recipient_label || "Family Share"} • Train {s.train_number}
                  </span>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                      s.is_revoked ? "bg-rose-50 text-rose-700 border border-rose-200" : "bg-emerald-50 text-emerald-700 border border-emerald-200"
                    }`}
                  >
                    {s.is_revoked ? "Revoked" : "Active"}
                  </span>
                </div>
                <p className="text-xs text-slate-500">
                  {s.boarding_station} → {s.destination_station} • Expires {new Date(s.expires_at_utc).toLocaleString()}
                </p>
              </div>

              <div className="flex items-center gap-2 shrink-0">
                {!s.is_revoked && (
                  <>
                    <Button
                      variant="outline"
                      size="sm"
                      leftIcon={copiedToken === s.share_token ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                      onClick={() => copyShareUrl(s)}
                    >
                      {copiedToken === s.share_token ? "Copied" : "Copy URL"}
                    </Button>
                    <a
                      href={`/share/${s.share_token}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="px-3 py-1.5 rounded-xl bg-sky-50 hover:bg-sky-100 text-sky-700 border border-sky-200 text-xs font-semibold inline-flex items-center gap-1"
                    >
                      Preview <ExternalLink className="w-3 h-3" />
                    </a>
                    <Button
                      variant="ghost"
                      size="sm"
                      className="text-rose-600 hover:bg-rose-50"
                      leftIcon={<XCircle className="w-3.5 h-3.5" />}
                      onClick={() => handleRevoke(s.share_token)}
                    >
                      Revoke
                    </Button>
                  </>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// 2. Journey Guardian Delay-Aware Alert Engine View
// ---------------------------------------------------------------------------

interface JourneyGuardianViewProps {
  activeJourneyId?: string;
  currentDelayMinutes?: number;
  currentLanguage?: LanguageCode;
  onOpenAuth?: () => void;
}

export function JourneyGuardianView({
  activeJourneyId,
  currentDelayMinutes = 0,
  currentLanguage = "en",
  onOpenAuth,
}: JourneyGuardianViewProps) {
  const auth = useOptionalAuth();
  const ex = useExtraTranslation(currentLanguage);
  const [simulatedDelay, setSimulatedDelay] = useState(currentDelayMinutes);
  const [schedule, setSchedule] = useState<DynamicAlertReschedule | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const hasValidJourney = Boolean(activeJourneyId && activeJourneyId.trim().length > 0);
  const canRecalculate = Boolean(auth?.isAuthenticated && hasValidJourney);

  const handleRecalculate = useCallback(async () => {
    if (!auth?.isAuthenticated || !activeJourneyId || !activeJourneyId.trim()) {
      setSchedule(null);
      return;
    }
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const res = await recalculateJourneyAlerts(activeJourneyId.trim(), simulatedDelay);
      setSchedule(res);
    } catch (err: unknown) {
      const msg =
        err instanceof Error && err.message
          ? err.message
          : "Unable to recalculate alert triggers right now.";
      setErrorMessage(msg);
      setSchedule(null);
    } finally {
      setIsLoading(false);
    }
  }, [auth?.isAuthenticated, activeJourneyId, simulatedDelay]);

  useEffect(() => {
    if (!auth?.isAuthenticated || !activeJourneyId || !activeJourneyId.trim()) {
      setSchedule(null);
      setErrorMessage(null);
      return;
    }
    void handleRecalculate();
  }, [auth?.isAuthenticated, activeJourneyId]);

  if (!auth?.isAuthenticated) {
    return (
      <Card variant="accent" className="p-8 sm:p-10 text-center max-w-xl mx-auto space-y-4">
        <div className="w-14 h-14 rounded-2xl bg-sky-50 text-sky-600 border border-sky-200 flex items-center justify-center mx-auto">
          <BellRing className="w-7 h-7" />
        </div>
        <h2 className="text-xl font-extrabold text-slate-900">Journey Guardian Alarms</h2>
        <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
          Sign in to configure personal delay-aware destination alarms and synchronize reminder timing with your saved journeys.
        </p>
        <Button variant="primary" size="md" leftIcon={<LogIn className="w-4 h-4" />} onClick={onOpenAuth}>
          {ex.signIn}
        </Button>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <Card variant="accent" className="p-6 sm:p-8 space-y-4">
        <div className="flex items-center gap-2 text-xs font-bold text-sky-700 uppercase tracking-wider">
          <BellRing className="w-4 h-4" /> Delay-Aware Arrival Protection
        </div>
        <h1 className="text-2xl font-extrabold text-slate-900">Journey Guardian Reminder Engine</h1>
        <p className="text-xs sm:text-sm text-slate-600">
          When verified railway feeds report delays, Journey Guardian shifts your 45m, 20m, 10m, and 5m wake-up triggers dynamically so you never wake up too early or miss your stop.
        </p>

        {!hasValidJourney ? (
          <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
            Select or create an active journey first to calculate destination reminder triggers.
          </div>
        ) : (
          <div className="flex flex-wrap items-center gap-4 pt-2">
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                Test Delay Offset: <strong className="text-sky-700">{simulatedDelay} min</strong>
              </label>
              <input
                type="range"
                min={0}
                max={120}
                step={5}
                value={simulatedDelay}
                onChange={(e) => setSimulatedDelay(Number(e.target.value))}
                className="w-56 accent-sky-600"
              />
            </div>
            <Button
              variant="primary"
              size="sm"
              isLoading={isLoading}
              disabled={!canRecalculate}
              leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
              onClick={handleRecalculate}
            >
              Recalculate Alert Triggers
            </Button>
          </div>
        )}

        {errorMessage && (
          <div
            role="alert"
            className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800 font-medium"
          >
            {errorMessage}
          </div>
        )}
      </Card>

      {schedule && (
        <Card className="p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-4 border-b border-slate-100">
            <div>
              <h3 className="text-base font-bold text-slate-900">Calculated Trigger Schedule (UTC / Local)</h3>
              <p className="text-xs text-slate-500">{schedule.reschedule_reason}</p>
            </div>
            <span
              className={`px-3 py-1 rounded-full border text-xs font-bold ${
                schedule.recalculated_eta_utc
                  ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                  : "bg-amber-50 border-amber-200 text-amber-800"
              }`}
            >
              ETA:{" "}
              {schedule.recalculated_eta_utc
                ? new Date(schedule.recalculated_eta_utc).toLocaleTimeString()
                : "Unavailable"}
            </span>
          </div>

          {Object.keys(schedule.alert_triggers_epoch_millis).length > 0 ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
              {Object.entries(schedule.alert_triggers_epoch_millis).map(([stage, epoch]) => (
                <div key={stage} className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
                  <span className="font-bold uppercase tracking-wider text-sky-700 text-[11px]">{stage}</span>
                  <p className="text-sm font-black text-slate-900">
                    {new Date(epoch).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                  </p>
                  <p className="text-[11px] text-slate-500">{new Date(epoch).toLocaleDateString()}</p>
                </div>
              ))}
            </div>
          ) : (
            <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
              Live arrival telemetry is unavailable, so dynamic alert trigger timestamps were not fabricated.
              {schedule.unavailable_reason ? ` (${schedule.unavailable_reason})` : ""}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// 3. Saved Places View
// ---------------------------------------------------------------------------

interface SavedPlacesViewProps {
  places: SavedPlaceRecord[];
  onRemovePlace: (id: string) => void;
  onExplorePlace: (stationCode: string) => void;
  onBrowseDestinations: () => void;
}

export function SavedPlacesView({
  places,
  onRemovePlace,
  onExplorePlace,
  onBrowseDestinations,
}: SavedPlacesViewProps) {
  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">Saved Places & Attractions</h1>
          <p className="text-xs sm:text-sm text-slate-500">
            Bookmarked destination hubs and attractions from your RailGuard travel exploration.
          </p>
        </div>
        <Button variant="primary" size="sm" onClick={onBrowseDestinations}>
          Explore More Destinations
        </Button>
      </div>

      {places.length === 0 ? (
        <Card className="p-10 text-center space-y-3">
          <Bookmark className="w-8 h-8 text-orange-400 mx-auto" />
          <h3 className="text-base font-bold text-slate-900">No Saved Places Yet</h3>
          <p className="text-xs text-slate-500 max-w-md mx-auto">
            Bookmark landmarks, cities, and local attractions inside Explore Destinations to build your itinerary shortlist.
          </p>
          <Button variant="outline" size="sm" onClick={onBrowseDestinations}>
            Open Explore Destinations
          </Button>
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {places.map((p) => (
            <Card key={p.id} className="p-5 flex flex-col justify-between space-y-4">
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-bold uppercase tracking-wider text-orange-700 bg-orange-50 border border-orange-200 px-2 py-0.5 rounded-full">
                    {p.category}
                  </span>
                  <span className="font-mono font-bold text-sky-700">{p.station_code}</span>
                </div>
                <h3 className="font-bold text-slate-900 text-base">{p.title}</h3>
                {p.summary && <p className="text-xs text-slate-600 line-clamp-3">{p.summary}</p>}
              </div>

              <div className="pt-3 border-t border-slate-100 flex items-center justify-between">
                <Button variant="outline" size="sm" onClick={() => onExplorePlace(p.station_code)}>
                  Open in Explorer
                </Button>
                <button
                  onClick={() => onRemovePlace(p.id)}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-colors"
                  title="Remove saved place"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// 4. Notifications & Preferences View
// ---------------------------------------------------------------------------

interface NotificationsViewProps {
  onOpenProfile?: () => void;
  onOpenAuth?: () => void;
}

export function NotificationsView({ onOpenProfile, onOpenAuth }: NotificationsViewProps) {
  const auth = useOptionalAuth();
  const user = auth?.user;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">Notifications & Alert Preferences</h1>
          <p className="text-xs sm:text-sm text-slate-500">
            Transparent delay alerts and Journey Guardian notification settings.
          </p>
        </div>
        {user ? (
          <Button variant="outline" size="sm" onClick={onOpenProfile}>
            Edit Preferences
          </Button>
        ) : (
          <Button variant="primary" size="sm" onClick={onOpenAuth}>
            Sign In to Sync
          </Button>
        )}
      </div>

      <Card className="p-6 space-y-4">
        <div className="flex items-start gap-3">
          <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 border border-sky-200 flex items-center justify-center shrink-0">
            <Bell className="w-5 h-5" />
          </div>
          <div className="space-y-1 text-xs">
            <h3 className="text-sm font-bold text-slate-900">
              {user ? `Notification Rules for ${user.display_name}` : "Guest Session Notification Status"}
            </h3>
            {user ? (
              <div className="space-y-1 text-slate-600">
                <p>
                  SMS Delay Alerts: <strong>{user.notification_preferences.sms_alerts ? "Enabled" : "Disabled"}</strong> • WhatsApp Updates:{" "}
                  <strong>{user.notification_preferences.whatsapp_alerts ? "Enabled" : "Disabled"}</strong>
                </p>
                <p>
                  Delay Threshold: <strong>{user.notification_preferences.delay_threshold_minutes} minutes</strong> • Arrival Lead Alert:{" "}
                  <strong>{user.notification_preferences.arrival_wake_up_lead_minutes} minutes</strong>
                </p>
              </div>
            ) : (
              <p className="text-slate-600">
                Sign in to persist personal delay thresholds, SMS/WhatsApp alert preferences, and arrival reminders across devices.
              </p>
            )}
          </div>
        </div>

        <div className="p-4 rounded-xl bg-teal-50/70 border border-teal-200 text-xs text-teal-900 flex items-center gap-2.5">
          <Shield className="w-4 h-4 text-teal-600 shrink-0" />
          <span>
            RailGuard never triggers spam notifications or background GPS wake-ups without explicit passenger opt-in.
          </span>
        </div>
      </Card>
    </div>
  );
}
