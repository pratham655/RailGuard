"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Mic,
  Sparkles,
  ShieldAlert,
  PhoneCall,
  X,
  Volume2,
  VolumeX,
  Square,
  Send,
  Loader2,
  AlertCircle,
  RefreshCw,
} from "lucide-react";
import { LanguageCode } from "@/lib/i18n";
import {
  API_BASE_URL,
  VoiceProvidersStatusResponse,
  getVoiceProviders,
  sendAssistantChat,
  synthesizeVoiceSpeech,
  transcribeVoiceAudio,
} from "@/lib/api";

interface VoiceAssistantModalProps {
  isOpen: boolean;
  onClose: () => void;
  currentLanguage?: LanguageCode;
  activeTrainNumber?: string;
}

interface VoiceAction {
  action_type: string;
  target: string;
  requires_user_confirmation: boolean;
  confirmation_prompt?: string;
}

interface VoiceTurnState {
  spokenResponse: string;
  title: string;
  subtitle: string;
  isSafetyIntent: boolean;
  providerLabel: string;
  action?: VoiceAction;
}

const SAFETY_KEYWORDS = [
  "emergency",
  "police",
  "help me",
  "danger",
  "attack",
  "medical",
  "doctor",
  "ambulance",
  "seat occupied",
  "occupying my seat",
  "seat dispute",
  "मदद",
  "पुलिस",
];

export function VoiceAssistantModal({
  isOpen,
  onClose,
  currentLanguage = "en",
  activeTrainNumber,
}: VoiceAssistantModalProps) {
  const [providerStatus, setProviderStatus] = useState<VoiceProvidersStatusResponse | null>(null);
  const [isRecording, setIsRecording] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [transcript, setTranscript] = useState("");
  const [manualInput, setManualInput] = useState("");
  const [micError, setMicError] = useState<string | null>(null);
  const [voiceNote, setVoiceNote] = useState<string | null>(null);
  const [turnResult, setTurnResult] = useState<VoiceTurnState | null>(null);
  const [hasAudioClip, setHasAudioClip] = useState(false);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const recordedChunksRef = useRef<Blob[]>([]);
  const cancelledRecordingRef = useRef(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioUrlRef = useRef<string | null>(null);

  const stopPlayback = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    if (audioUrlRef.current) {
      URL.revokeObjectURL(audioUrlRef.current);
      audioUrlRef.current = null;
    }
    setIsSpeaking(false);
  };

  const cleanupMediaRecorder = (cancelResult: boolean) => {
    cancelledRecordingRef.current = cancelResult;
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      try {
        mediaRecorderRef.current.stop();
      } catch {
        // Ignore already-stopped recorder
      }
    }
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }
    mediaRecorderRef.current = null;
    setIsRecording(false);
  };

  useEffect(() => {
    if (!isOpen) {
      cleanupMediaRecorder(true);
      stopPlayback();
      return;
    }

    let cancelled = false;
    getVoiceProviders()
      .then((info) => {
        if (!cancelled && info) {
          setProviderStatus(info);
        }
      })
      .catch(() => {});

    return () => {
      cancelled = true;
      cleanupMediaRecorder(true);
      stopPlayback();
    };
  }, [isOpen]);

  if (!isOpen) return null;

  const currentLangSupport = providerStatus?.language_support.find(
    (l) => l.code === currentLanguage
  );

  const playSpokenResponse = async (textToSpeak: string) => {
    stopPlayback();
    setVoiceNote(null);
    setHasAudioClip(false);

    try {
      const tts = await synthesizeVoiceSpeech(textToSpeak, currentLanguage);
      const url = URL.createObjectURL(tts.audioBlob);
      audioUrlRef.current = url;
      setHasAudioClip(true);

      const audio = new Audio(url);
      audioRef.current = audio;
      audio.onended = () => setIsSpeaking(false);
      audio.onerror = () => setIsSpeaking(false);

      setIsSpeaking(true);
      await audio.play().catch(() => {
        // Autoplay may be blocked by browser policy; replay button remains active
        setIsSpeaking(false);
        setVoiceNote("Tap Replay Audio to hear spoken response.");
      });
    } catch (err: any) {
      setIsSpeaking(false);
      setVoiceNote(
        err?.message ||
          "Spoken voice playback unavailable right now — showing full text answer."
      );
    }
  };

  const processQueryText = async (spokenText: string) => {
    const clean = spokenText.trim();
    if (!clean) return;
    setTranscript(clean);
    setIsProcessing(true);
    setVoiceNote(null);

    try {
      const lower = clean.toLowerCase();
      const looksSafety = SAFETY_KEYWORDS.some((kw) => lower.includes(kw));

      if (looksSafety) {
        const res = await fetch(`${API_BASE_URL}/api/v1/voice/interpret`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ spoken_text: clean, language_code: currentLanguage }),
        });
        if (!res.ok) throw new Error("Voice safety lookup failed");
        const data = await res.json();
        setTurnResult({
          spokenResponse: data.spoken_response,
          title: data.display_title,
          subtitle: data.display_message,
          isSafetyIntent: Boolean(data.is_deterministic_safety_intent),
          providerLabel: "Deterministic Safety Router",
          action: data.action,
        });
        await playSpokenResponse(data.spoken_response);
        return;
      }

      const queryWithContext =
        activeTrainNumber && !/\b\d{4,5}\b/.test(clean)
          ? `${clean} (Active train: ${activeTrainNumber})`
          : clean;

      const aiReply = await sendAssistantChat(queryWithContext, [], currentLanguage);
      setTurnResult({
        spokenResponse: aiReply.response,
        title: "RailGuard AI Voice Companion",
        subtitle: aiReply.used_local_llm
          ? `Local Ollama • ${aiReply.model_used}`
          : aiReply.used_external_llm
          ? `OpenRouter • ${aiReply.model_used}`
          : "Grounded Railway Records Fallback",
        isSafetyIntent: false,
        providerLabel: aiReply.provider_id,
      });
      await playSpokenResponse(aiReply.response);
    } catch {
      setTurnResult({
        spokenResponse:
          "Voice backend service is currently unreachable. For emergencies dial 139 for RailMadad or 112 for Police.",
        title: "Voice Service Unavailable",
        subtitle: "Using offline text safety fallback.",
        isSafetyIntent: false,
        providerLabel: "offline-fallback",
      });
    } finally {
      setIsProcessing(false);
    }
  };

  const handleStartRecording = async () => {
    setMicError(null);
    setVoiceNote(null);
    stopPlayback();

    if (
      typeof navigator === "undefined" ||
      !navigator.mediaDevices ||
      typeof navigator.mediaDevices.getUserMedia !== "function" ||
      typeof MediaRecorder === "undefined"
    ) {
      setMicError(
        "Microphone recording is not supported in this browser environment. Please use typed voice input below."
      );
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;
      recordedChunksRef.current = [];
      cancelledRecordingRef.current = false;

      const preferredMime = MediaRecorder.isTypeSupported?.("audio/webm")
        ? "audio/webm"
        : "";
      const recorder = preferredMime
        ? new MediaRecorder(stream, { mimeType: preferredMime })
        : new MediaRecorder(stream);

      recorder.ondataavailable = (evt) => {
        if (evt.data && evt.data.size > 0) {
          recordedChunksRef.current.push(evt.data);
        }
      };

      recorder.onstop = async () => {
        const wasCancelled = cancelledRecordingRef.current;
        const chunks = recordedChunksRef.current;
        if (mediaStreamRef.current) {
          mediaStreamRef.current.getTracks().forEach((t) => t.stop());
          mediaStreamRef.current = null;
        }
        setIsRecording(false);

        if (wasCancelled || chunks.length === 0) {
          return;
        }

        const audioBlob = new Blob(chunks, {
          type: recorder.mimeType || "audio/webm",
        });

        setIsProcessing(true);
        try {
          const stt = await transcribeVoiceAudio(audioBlob, currentLanguage);
          setTranscript(stt.text);
          await processQueryText(stt.text);
        } catch (err: any) {
          setIsProcessing(false);
          const statusCode = err?.status;
          const retryAfter = err?.retryAfter;
          let friendly = err?.message || "Speech transcription unavailable right now. Use typed voice query below.";
          if (statusCode === 402) {
            friendly = retryAfter
              ? `OpenRouter audio budget limit temporarily reached. Retry after ${retryAfter}s or type your query below.`
              : `OpenRouter voice billing/credit limit: ${err?.message || "Insufficient OpenRouter audio credits."} Typed voice input below works right away.`;
          } else if (statusCode === 401) {
            friendly = "OpenRouter voice authentication failed on the backend. Typed fallback input remains active below.";
          } else if (statusCode === 429) {
            friendly = retryAfter
              ? `Voice service rate-limited. Wait ${retryAfter}s or type your query below.`
              : "Voice service rate-limited. Wait briefly or type your query below.";
          } else if (statusCode === 503) {
            friendly = "Voice provider is temporarily unavailable. Type your railway question below.";
          }
          setMicError(friendly);
        }
      };

      mediaRecorderRef.current = recorder;
      recorder.start();
      setIsRecording(true);
    } catch (err: any) {
      const msg =
        err?.name === "NotAllowedError"
          ? "Microphone permission was denied. Allow mic access in browser settings or type your query below."
          : "No microphone detected or access failed. Type your railway question below instead.";
      setMicError(msg);
      setIsRecording(false);
    }
  };

  const handleStopAndSend = () => {
    cleanupMediaRecorder(false);
  };

  const handleCancelRecording = () => {
    cleanupMediaRecorder(true);
    setVoiceNote("Recording cancelled.");
  };

  const handleManualSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!manualInput.trim() || isProcessing) return;
    const text = manualInput.trim();
    setManualInput("");
    await processQueryText(text);
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white border border-slate-200 rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-2xl max-h-[90vh] overflow-y-auto">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div>
            <div className="flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-teal-600" />
              <h3 className="text-lg font-bold text-slate-900">RailGuard Voice Agent</h3>
            </div>
            <p className="text-[11px] text-slate-500 mt-0.5 flex items-center gap-1.5">
              <span className="px-1.5 py-0.5 rounded bg-sky-50 border border-sky-200 text-sky-700 font-semibold text-[10px]">
                AI-Generated Voice
              </span>
              <span>
                {providerStatus?.active_stt_provider === "faster_whisper"
                  ? `Local faster-whisper • ${providerStatus.stt_model} (${currentLanguage.toUpperCase()})`
                  : providerStatus?.openrouter_configured
                  ? `OpenRouter • ${providerStatus.stt_model} (${currentLanguage.toUpperCase()})`
                  : `Text Fallback Ready (${currentLanguage.toUpperCase()})`}
              </span>
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close Voice Agent"
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Honest Language Capability Note */}
        {currentLangSupport && (
          <div className="px-3 py-2 rounded-xl bg-slate-50 border border-slate-200 text-[11px] text-slate-600 flex items-start gap-2">
            <AlertCircle className="w-3.5 h-3.5 text-sky-600 shrink-0 mt-0.5" />
            <span>
              <strong>{currentLangSupport.name}:</strong> {currentLangSupport.note}
            </span>
          </div>
        )}

        {/* Microphone Error Banner */}
        {micError && (
          <div className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-start gap-2">
            <AlertCircle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <span>{micError}</span>
          </div>
        )}

        {/* Primary Mic Control & Waveform */}
        <div className="flex flex-col items-center justify-center py-3 space-y-3">
          <div className="flex items-center gap-4">
            {!isRecording ? (
              <button
                type="button"
                onClick={handleStartRecording}
                disabled={isProcessing}
                aria-label="Start Voice Recording"
                className="w-20 h-20 rounded-full flex items-center justify-center bg-gradient-to-br from-sky-600 to-teal-600 hover:from-sky-500 hover:to-teal-500 text-white shadow-lg transition-all disabled:opacity-50"
              >
                {isProcessing ? (
                  <Loader2 className="w-8 h-8 animate-spin" />
                ) : (
                  <Mic className="w-8 h-8" />
                )}
              </button>
            ) : (
              <>
                <button
                  type="button"
                  onClick={handleStopAndSend}
                  aria-label="Stop and Send Recording"
                  className="w-20 h-20 rounded-full flex items-center justify-center bg-rose-500 hover:bg-rose-600 ring-4 ring-rose-500/30 animate-pulse text-white shadow-lg"
                >
                  <Square className="w-7 h-7 fill-current" />
                </button>
                <button
                  type="button"
                  onClick={handleCancelRecording}
                  aria-label="Cancel Recording"
                  className="px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-600 hover:bg-slate-100"
                >
                  Cancel
                </button>
              </>
            )}
          </div>

          <p className="text-xs font-medium text-slate-500 text-center">
            {isRecording
              ? "Listening... Tap Stop when finished speaking"
              : isProcessing
              ? "Transcribing & verifying railway records..."
              : isSpeaking
              ? "Speaking AI-generated audio reply..."
              : "Tap microphone to speak or type below"}
          </p>

          {voiceNote && !turnResult && (
            <p className="text-xs text-slate-500 italic text-center">{voiceNote}</p>
          )}

          {transcript && (
            <div className="w-full px-3 py-2 rounded-xl bg-sky-50/70 border border-sky-200 text-xs text-slate-800">
              <span className="text-[10px] font-bold uppercase tracking-wider text-sky-700 block">
                Transcript Preview
              </span>
              &ldquo;{transcript}&rdquo;
            </div>
          )}
        </div>

        {/* Voice Response Card + Audio Playback Controls */}
        {turnResult && (
          <div
            className={`p-4 rounded-xl border space-y-2.5 ${
              turnResult.isSafetyIntent
                ? "bg-rose-50 border-rose-200 text-slate-900"
                : "bg-slate-50 border-slate-200 text-slate-900"
            }`}
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-1.5 text-sm font-bold">
                  {turnResult.isSafetyIntent ? (
                    <ShieldAlert className="w-4 h-4 text-rose-600" />
                  ) : (
                    <Volume2 className="w-4 h-4 text-sky-600" />
                  )}
                  <span>{turnResult.title}</span>
                </div>
                <p className="text-[11px] text-slate-500 mt-0.5">{turnResult.subtitle}</p>
              </div>

              <div className="flex items-center gap-1.5 shrink-0">
                {isSpeaking ? (
                  <button
                    type="button"
                    onClick={stopPlayback}
                    aria-label="Stop Speaking"
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-rose-100 text-rose-700 border border-rose-200 text-[11px] font-bold hover:bg-rose-200"
                  >
                    <VolumeX className="w-3.5 h-3.5" /> Stop
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => playSpokenResponse(turnResult.spokenResponse)}
                    aria-label={hasAudioClip ? "Replay Audio" : "Play Audio"}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white text-sky-700 border border-sky-200 text-[11px] font-bold hover:bg-sky-50"
                  >
                    {hasAudioClip ? (
                      <RefreshCw className="w-3 h-3" />
                    ) : (
                      <Volume2 className="w-3.5 h-3.5" />
                    )}
                    {hasAudioClip ? "Replay" : "Speak"}
                  </button>
                )}
              </div>
            </div>

            <p className="text-xs leading-relaxed text-slate-800 whitespace-pre-wrap">
              {turnResult.spokenResponse}
            </p>

            {voiceNote && (
              <p className="text-[11px] text-slate-500 italic">{voiceNote}</p>
            )}

            {turnResult.action?.action_type === "CALL_CONFIRMATION" && (
              <a
                href={turnResult.action.target}
                className="w-full py-2.5 px-4 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-bold flex items-center justify-center gap-2 shadow-sm"
              >
                <PhoneCall className="w-4 h-4" />
                {turnResult.action.confirmation_prompt || "Confirm Emergency Dial"}
              </a>
            )}
          </div>
        )}

        {/* Quick Voice Presets & Text Input Fallback */}
        <div className="pt-2 border-t border-slate-100 space-y-2.5">
          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={() => processQueryText("Is train 12951 delayed?")}
              className="text-left p-2 rounded-xl bg-slate-50 hover:bg-sky-50 border border-slate-200 text-[11px] text-slate-700 font-medium transition-colors"
            >
              &ldquo;Is train 12951 delayed?&rdquo;
            </button>
            <button
              type="button"
              onClick={() => processQueryText("Someone is on my seat")}
              className="text-left p-2 rounded-xl bg-slate-50 hover:bg-sky-50 border border-slate-200 text-[11px] text-slate-700 font-medium transition-colors"
            >
              &ldquo;Someone is on my seat&rdquo;
            </button>
            <button
              type="button"
              onClick={() => processQueryText("What facilities are at NDLS?")}
              className="text-left p-2 rounded-xl bg-slate-50 hover:bg-sky-50 border border-slate-200 text-[11px] text-slate-700 font-medium transition-colors"
            >
              &ldquo;Station amenities NDLS&rdquo;
            </button>
            <button
              type="button"
              onClick={() => processQueryText("I need emergency police help")}
              className="text-left p-2 rounded-xl bg-rose-50 hover:bg-rose-100 border border-rose-200 text-[11px] text-rose-700 font-semibold transition-colors"
            >
              &ldquo;Emergency 112 / 139&rdquo;
            </button>
          </div>

          <form onSubmit={handleManualSubmit} className="flex gap-2">
            <input
              type="text"
              value={manualInput}
              onChange={(e) => setManualInput(e.target.value)}
              placeholder="Or type a question for spoken / text fallback..."
              aria-label="Typed voice fallback input"
              className="flex-1 bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs text-slate-900 placeholder-slate-400 focus:outline-none focus:bg-white focus:border-sky-500"
            />
            <button
              type="submit"
              disabled={!manualInput.trim() || isProcessing}
              aria-label="Submit voice text query"
              className="px-3 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold disabled:opacity-50 inline-flex items-center gap-1"
            >
              <Send className="w-3.5 h-3.5" />
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
