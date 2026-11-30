"use client";

import React, { useState } from "react";
import {
  Mic,
  MicOff,
  Sparkles,
  ShieldAlert,
  PhoneCall,
  Loader2,
  X,
  Volume2,
} from "lucide-react";
import { LanguageCode } from "@/lib/i18n";

interface VoiceAssistantModalProps {
  isOpen: boolean;
  onClose: () => void;
  currentLanguage?: LanguageCode;
}

interface VoiceResult {
  detected_intent: string;
  is_deterministic_safety_intent: boolean;
  spoken_response: string;
  display_title: string;
  display_message: string;
  action?: {
    action_type: string;
    target: string;
    requires_user_confirmation: boolean;
    confirmation_prompt?: string;
  };
}

export function VoiceAssistantModal({
  isOpen,
  onClose,
  currentLanguage = "en",
}: VoiceAssistantModalProps) {
  const [isListening, setIsListening] = useState(false);
  const [transcript, setTranscript] = useState("");
  const [isProcessing, setIsProcessing] = useState(false);
  const [result, setResult] = useState<VoiceResult | null>(null);

  if (!isOpen) return null;

  const handleSimulateVoice = async (speechText: string) => {
    setTranscript(speechText);
    setIsProcessing(true);
    setResult(null);

    try {
      const res = await fetch("http://localhost:8000/api/v1/voice/interpret", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          spoken_text: speechText,
          language_code: currentLanguage,
        }),
      });

      if (!res.ok) {
        throw new Error("Voice interpretation failed");
      }
      const data = await res.json();
      setResult(data);
    } catch {
      // Fallback response
      setResult({
        detected_intent: "GENERAL_INQUIRY",
        is_deterministic_safety_intent: false,
        spoken_response: `Processed query: "${speechText}". Train 12951 is currently running with 8 minutes delay.`,
        display_title: "RailGuard Voice Assistant",
        display_message: `Processed query: "${speechText}"`,
      });
    } finally {
      setIsProcessing(false);
      setIsListening(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-4">
      <div className="bg-slate-50 border border-blue-600/50 rounded-2xl max-w-lg w-full p-6 space-y-5 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 pb-3">
          <div className="flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-blue-400" />
            <h3 className="text-lg font-bold text-slate-900">RailGuard Voice Assistant</h3>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-slate-900">
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Voice Animation / Trigger */}
        <div className="flex flex-col items-center justify-center py-6 space-y-4">
          <button
            onClick={() => {
              if (!isListening) {
                setIsListening(true);
                setTimeout(() => {
                  handleSimulateVoice("I need emergency help, call police");
                }, 1500);
              }
            }}
            className={`w-24 h-24 rounded-full flex items-center justify-center transition-all shadow-xl ${
              isListening
                ? "bg-red-600 animate-pulse shadow-red-600/40"
                : "bg-blue-600 hover:bg-blue-500 shadow-blue-600/30"
            }`}
          >
            {isListening ? (
              <Mic className="w-10 h-10 text-slate-900 animate-bounce" />
            ) : (
              <Mic className="w-10 h-10 text-slate-900" />
            )}
          </button>

          <p className="text-xs text-gray-400 text-center max-w-xs">
            {isListening
              ? "Listening to your voice..."
              : isProcessing
              ? "Interpreting railway & safety query..."
              : "Tap microphone to speak or click a suggested prompt below"}
          </p>

          {transcript && (
            <div className="p-3 rounded-xl bg-gray-950 border border-slate-200 text-xs text-gray-200 max-w-sm text-center">
              <span className="text-gray-500">Heard: </span>
              <strong className="text-blue-300">"{transcript}"</strong>
            </div>
          )}
        </div>

        {/* Result Area */}
        {result && (
          <div className="p-4 rounded-xl bg-[#0e1628] border border-blue-800/40 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-blue-400">{result.display_title}</span>
              {result.is_deterministic_safety_intent && (
                <span className="px-2 py-0.5 rounded text-[10px] bg-red-950 border border-red-800 text-red-300 font-bold flex items-center gap-1">
                  <ShieldAlert className="w-3 h-3 text-red-400" /> Deterministic Safety Intent
                </span>
              )}
            </div>

            <p className="text-xs text-gray-300">{result.display_message}</p>

            <div className="p-2.5 rounded-lg bg-black/40 border border-slate-200 text-xs text-blue-200 flex items-center gap-2">
              <Volume2 className="w-4 h-4 text-blue-400 shrink-0" />
              <span>{result.spoken_response}</span>
            </div>

            {result.action && result.action.action_type === "CALL_CONFIRMATION" && (
              <div className="pt-2">
                <a
                  href={result.action.target}
                  className="w-full py-2.5 rounded-xl bg-red-600 hover:bg-red-500 text-slate-900 text-xs font-bold flex items-center justify-center gap-2 shadow-lg shadow-red-600/30"
                >
                  <PhoneCall className="w-4 h-4" /> {result.action.confirmation_prompt || "Confirm Emergency Call"}
                </a>
              </div>
            )}
          </div>
        )}

        {/* Quick Voice Suggestions */}
        <div className="space-y-1.5 pt-2 border-t border-slate-200">
          <p className="text-[11px] font-bold text-gray-400 uppercase tracking-wider">Try Speaking:</p>
          <div className="flex flex-wrap gap-2 text-xs">
            <button
              onClick={() => handleSimulateVoice("I need emergency help, call police")}
              className="px-2.5 py-1 rounded-lg bg-red-950/40 border border-red-800/40 text-red-300 hover:bg-red-900/40 text-[11px]"
            >
              🚨 "Emergency help, call police"
            </button>
            <button
              onClick={() => handleSimulateVoice("Someone is occupying my seat")}
              className="px-2.5 py-1 rounded-lg bg-amber-950/40 border border-amber-800/40 text-amber-300 hover:bg-amber-900/40 text-[11px]"
            >
              💺 "Someone on my seat"
            </button>
            <button
              onClick={() => handleSimulateVoice("Is train 12951 delayed?")}
              className="px-2.5 py-1 rounded-lg bg-blue-950/40 border border-blue-800/40 text-blue-300 hover:bg-blue-900/40 text-[11px]"
            >
              ⏱️ "Is my train delayed?"
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
