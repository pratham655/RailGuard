"use client";

import React, { useState } from "react";
import {
  X,
  User,
  Mail,
  Shield,
  Bell,
  Sliders,
  Trash2,
  LogOut,
  CheckCircle,
  AlertTriangle,
  Globe,
  Radio,
} from "lucide-react";
import { useAuth, UserResponse } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { LANGUAGES, LanguageCode } from "@/lib/i18n";

interface UserProfileModalProps {
  isOpen: boolean;
  onClose: () => void;
  onLanguageChanged?: (lang: LanguageCode) => void;
}

export function UserProfileModal({ isOpen, onClose, onLanguageChanged }: UserProfileModalProps) {
  const { user, updateProfile, logout, deleteAccount } = useAuth();

  const [displayName, setDisplayName] = useState(user?.display_name || "");
  const [preferredLang, setPreferredLang] = useState<LanguageCode>((user?.preferred_language as LanguageCode) || "en");
  const [smsAlerts, setSmsAlerts] = useState(user?.notification_preferences?.sms_alerts || false);
  const [whatsappAlerts, setWhatsappAlerts] = useState(user?.notification_preferences?.whatsapp_alerts || false);
  const [wheelchairAssistance, setWheelchairAssistance] = useState(
    user?.accessibility_preferences?.wheelchair_assistance_required || false
  );
  const [delayThreshold, setDelayThreshold] = useState(user?.notification_preferences?.delay_threshold_minutes || 15);

  const [isSaving, setIsSaving] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [feedbackMessage, setFeedbackMessage] = useState<string | null>(null);

  if (!isOpen || !user) return null;

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSaving(true);
    setFeedbackMessage(null);

    try {
      await updateProfile({
        display_name: displayName,
        preferred_language: preferredLang,
        notification_preferences: {
          sms_alerts: smsAlerts,
          whatsapp_alerts: whatsappAlerts,
          delay_threshold_minutes: delayThreshold,
          arrival_wake_up_lead_minutes: 45,
        },
        accessibility_preferences: {
          wheelchair_assistance_required: wheelchairAssistance,
          high_contrast_ui: user.accessibility_preferences?.high_contrast_ui || false,
          large_text: user.accessibility_preferences?.large_text || false,
        },
      });
      onLanguageChanged?.(preferredLang);
      setFeedbackMessage("Profile preferences successfully saved.");
      setTimeout(() => setFeedbackMessage(null), 3000);
    } catch {
      setFeedbackMessage("Failed to update profile settings.");
    } finally {
      setIsSaving(false);
    }
  };

  const handleDeleteAccount = async () => {
    setIsDeleting(true);
    try {
      await deleteAccount();
      onClose();
    } catch {
      setFeedbackMessage("Failed to delete account. Please try again.");
      setIsDeleting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs animate-in fade-in duration-200">
      <div className="relative w-full max-w-lg bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden flex flex-col max-h-[90vh]">
        {/* Header */}
        <div className="px-6 py-5 border-b border-slate-100 flex items-center justify-between bg-slate-50/80">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-sky-600 text-white flex items-center justify-center font-bold text-base shadow-xs">
              {user.display_name.charAt(0).toUpperCase()}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base font-bold text-slate-900 tracking-tight">{user.display_name}</h2>
                <span className="text-[10px] uppercase font-bold bg-sky-100 text-sky-700 border border-sky-200 px-2 py-0.5 rounded-full">
                  {user.auth_provider === "google" ? "Google" : "Passenger"}
                </span>
              </div>
              <p className="text-xs text-slate-500">{user.email}</p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Form Body */}
        <div className="p-6 overflow-y-auto space-y-6">
          {feedbackMessage && (
            <div className="p-3 rounded-xl bg-sky-50 border border-sky-200 text-sky-800 text-xs flex items-center gap-2">
              <CheckCircle className="w-4 h-4 text-sky-600 shrink-0" />
              <span>{feedbackMessage}</span>
            </div>
          )}

          <form onSubmit={handleSave} className="space-y-5">
            {/* Passenger Information */}
            <div className="space-y-3">
              <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
                <User className="w-3.5 h-3.5" /> Passenger Profile
              </h3>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Display Name</label>
                <input
                  type="text"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-900 focus:outline-hidden focus:ring-2 focus:ring-sky-500/20 focus:border-sky-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Preferred Language</label>
                <select
                  value={preferredLang}
                  onChange={(e) => setPreferredLang(e.target.value as LanguageCode)}
                  className="w-full px-3 py-2 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-900 focus:outline-hidden focus:ring-2 focus:ring-sky-500/20 focus:border-sky-500"
                >
                  {LANGUAGES.map((l) => (
                    <option key={l.code} value={l.code}>
                      {l.nativeName} ({l.name})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {/* Notification Preferences */}
            <div className="space-y-3 pt-4 border-t border-slate-100">
              <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
                <Bell className="w-3.5 h-3.5" /> Journey Alerts & Reminders
              </h3>
              <div className="space-y-2">
                <label className="flex items-center justify-between p-3 rounded-xl border border-slate-200 bg-slate-50/50 hover:bg-slate-50 cursor-pointer">
                  <div>
                    <div className="text-xs font-semibold text-slate-800">SMS Critical Delay Alerts</div>
                    <div className="text-[11px] text-slate-500">Receive automated SMS notifications when delays exceed threshold</div>
                  </div>
                  <input
                    type="checkbox"
                    checked={smsAlerts}
                    onChange={(e) => setSmsAlerts(e.target.checked)}
                    className="w-4 h-4 text-sky-600 rounded-sm focus:ring-sky-500"
                  />
                </label>

                <label className="flex items-center justify-between p-3 rounded-xl border border-slate-200 bg-slate-50/50 hover:bg-slate-50 cursor-pointer">
                  <div>
                    <div className="text-xs font-semibold text-slate-800">WhatsApp Live Updates</div>
                    <div className="text-[11px] text-slate-500">Receive platform changes and wake-up countdowns via WhatsApp</div>
                  </div>
                  <input
                    type="checkbox"
                    checked={whatsappAlerts}
                    onChange={(e) => setWhatsappAlerts(e.target.checked)}
                    className="w-4 h-4 text-sky-600 rounded-sm focus:ring-sky-500"
                  />
                </label>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Delay Alert Threshold: <strong className="text-sky-700">{delayThreshold} minutes</strong>
                  </label>
                  <input
                    type="range"
                    min={5}
                    max={60}
                    step={5}
                    value={delayThreshold}
                    onChange={(e) => setDelayThreshold(parseInt(e.target.value))}
                    className="w-full accent-sky-600"
                  />
                </div>
              </div>
            </div>

            {/* Accessibility Preferences */}
            <div className="space-y-3 pt-4 border-t border-slate-100">
              <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
                <Sliders className="w-3.5 h-3.5" /> Accessibility Assistance
              </h3>
              <label className="flex items-center justify-between p-3 rounded-xl border border-slate-200 bg-slate-50/50 hover:bg-slate-50 cursor-pointer">
                <div>
                  <div className="text-xs font-semibold text-slate-800">Station Wheelchair Assistance</div>
                  <div className="text-[11px] text-slate-500">Automatically highlight ramp & wheelchair routes at halt stations</div>
                </div>
                <input
                  type="checkbox"
                  checked={wheelchairAssistance}
                  onChange={(e) => setWheelchairAssistance(e.target.checked)}
                  className="w-4 h-4 text-sky-600 rounded-sm focus:ring-sky-500"
                />
              </label>
            </div>

            <Button type="submit" disabled={isSaving} variant="primary" className="w-full">
              {isSaving ? "Saving..." : "Save Preferences"}
            </Button>
          </form>

          {/* Account Actions & Danger Zone */}
          <div className="pt-6 border-t border-slate-100 flex flex-col gap-3">
            <button
              onClick={() => {
                logout();
                onClose();
              }}
              className="w-full py-2.5 px-4 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold flex items-center justify-center gap-2 transition-colors shadow-xs"
            >
              <LogOut className="w-4 h-4 text-slate-500" />
              <span>Sign Out of Account</span>
            </button>

            {!showDeleteConfirm ? (
              <button
                onClick={() => setShowDeleteConfirm(true)}
                className="w-full py-2 px-3 text-rose-600 hover:text-rose-700 text-xs font-medium hover:underline flex items-center justify-center gap-1.5"
              >
                <Trash2 className="w-3.5 h-3.5" />
                <span>Delete Account & Purge Data</span>
              </button>
            ) : (
              <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 space-y-3">
                <div className="flex items-start gap-2 text-rose-800 text-xs">
                  <AlertTriangle className="w-4 h-4 shrink-0 text-rose-600 mt-0.5" />
                  <div>
                    <strong className="block font-semibold">Permanently delete account?</strong>
                    <span>All personal journeys, sync history, and active sessions will be permanently purged.</span>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    onClick={handleDeleteAccount}
                    disabled={isDeleting}
                    variant="danger"
                    size="sm"
                    className="flex-1"
                  >
                    {isDeleting ? "Deleting..." : "Confirm Delete"}
                  </Button>
                  <Button
                    onClick={() => setShowDeleteConfirm(false)}
                    variant="outline"
                    size="sm"
                    className="flex-1"
                  >
                    Cancel
                  </Button>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
