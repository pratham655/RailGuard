"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Sparkles,
  Send,
  X,
  Bot,
  User,
  ShieldCheck,
  Loader2,
  RotateCcw,
  RefreshCw,
  AlertTriangle,
} from "lucide-react";
import {
  AssistantHistoryMessage,
  streamAssistantChat,
} from "@/lib/api";
import { LanguageCode } from "@/lib/i18n";

interface AssistantChatModalProps {
  isOpen: boolean;
  onClose: () => void;
  activeTrainNumber?: string;
  currentLanguage?: LanguageCode;
}

interface Message {
  id: string;
  sender: "user" | "assistant";
  text: string;
  tools?: string[];
  modelUsed?: string;
  providerId?: string;
  usedExternalLlm?: boolean;
  usedLocalLlm?: boolean;
  fallbackReason?: string | null;
  isError?: boolean;
  retryPrompt?: string;
}

function makeWelcomeMessage(activeTrainNumber?: string): Message {
  return {
    id: "welcome",
    sender: "assistant",
    text: activeTrainNumber
      ? `Hello! I am RailGuard AI Assistant. Ask me about Train ${activeTrainNumber}, station amenities, destination places, or safety helplines.`
      : "Hello! I am RailGuard AI Assistant. Ask about train schedules (curated verified or 2017 historical baseline), station facilities, destination attractions, or railway helplines (139 / 112).",
    modelUsed: "grounded-system",
  };
}

export function AssistantChatModal({
  isOpen,
  onClose,
  activeTrainNumber,
  currentLanguage = "en",
}: AssistantChatModalProps) {
  const [messages, setMessages] = useState<Message[]>([makeWelcomeMessage(activeTrainNumber)]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isStreaming, setIsStreaming] = useState(false);
  const abortControllerRef = useRef<AbortController | null>(null);
  const endOfMessagesRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endOfMessagesRef.current?.scrollIntoView?.({ behavior: "smooth" });
  }, [messages, isLoading]);

  useEffect(() => {
    if (!isOpen && abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const suggestedPrompts = [
    activeTrainNumber
      ? `Is train ${activeTrainNumber} running late?`
      : "Is train 12951 running late?",
    "What facilities are at NDLS station?",
    "Places to visit near MYS station",
    "What are the verified railway emergency helplines?",
  ];

  const handleReset = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    setIsLoading(false);
    setIsStreaming(false);
    setMessages([makeWelcomeMessage(activeTrainNumber)]);
  };

  const submitQuery = async (rawText: string, appendUserBubble = true) => {
    const userText = rawText.trim();
    if (!userText || isLoading) return;

    const historySnapshot: AssistantHistoryMessage[] = messages
      .filter((m) => m.id !== "welcome" && !m.isError && m.text.trim().length > 0)
      .slice(-6)
      .map((m) => ({
        role: m.sender === "user" ? "user" : "assistant",
        content: m.text,
      }));

    if (appendUserBubble) {
      setMessages((prev) => [
        ...prev,
        { id: `u-${Date.now()}`, sender: "user", text: userText },
      ]);
    }

    const assistantMsgId = `a-${Date.now()}`;
    setIsLoading(true);
    setIsStreaming(true);

    const controller = new AbortController();
    abortControllerRef.current = controller;

    // Seed streaming placeholder cleanly
    let placeholderAdded = false;

    try {
      const result = await streamAssistantChat(
        userText,
        historySnapshot,
        currentLanguage,
        {
          onMeta: (meta) => {
            if (!placeholderAdded) {
              placeholderAdded = true;
              setMessages((prev) => [
                ...prev,
                {
                  id: assistantMsgId,
                  sender: "assistant",
                  text: "",
                  tools: meta.tools_called,
                  modelUsed: meta.model_used,
                  providerId: meta.provider_id,
                  usedExternalLlm: meta.used_external_llm,
                  usedLocalLlm: meta.used_local_llm,
                },
              ]);
            }
          },
          onDelta: (chunk) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId ? { ...m, text: m.text + chunk } : m
              )
            );
          },
          onFallback: (fb) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      text: fb.response,
                      usedExternalLlm: false,
                      fallbackReason: fb.fallback_reason,
                    }
                  : m
              )
            );
          },
        },
        controller.signal
      );

      if (!placeholderAdded) {
        setMessages((prev) => [
          ...prev,
          {
            id: assistantMsgId,
            sender: "assistant",
            text: result.response,
            tools: result.tools_called,
            modelUsed: result.model_used,
            providerId: result.provider_id,
            usedExternalLlm: result.used_external_llm,
            usedLocalLlm: result.used_local_llm,
            fallbackReason: result.fallback_reason,
          },
        ]);
      } else {
        // Ensure final accumulated metadata is synced
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantMsgId
              ? {
                  ...m,
                  text: m.text || result.response,
                  tools: m.tools && m.tools.length > 0 ? m.tools : result.tools_called,
                  modelUsed: result.model_used || m.modelUsed,
                  providerId: result.provider_id || m.providerId,
                  usedExternalLlm: result.used_external_llm,
                  usedLocalLlm: result.used_local_llm,
                  fallbackReason: result.fallback_reason ?? m.fallbackReason,
                }
              : m
          )
        );
      }
    } catch {
      const fallbackMsg: Message = {
        id: assistantMsgId,
        sender: "assistant",
        text: "RailGuard Assistant cannot reach the backend right now. Live running status and AI answers are unavailable offline. Verified official railway emergency helplines: 139 (RailMadad) and 112 (Emergency Police).",
        isError: true,
        retryPrompt: userText,
      };
      setMessages((prev) =>
        placeholderAdded
          ? prev.map((m) => (m.id === assistantMsgId ? fallbackMsg : m))
          : [...prev, fallbackMsg]
      );
    } finally {
      abortControllerRef.current = null;
      setIsLoading(false);
      setIsStreaming(false);
    }
  };

  const handleSend = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!input.trim() || isLoading) return;
    const text = input.trim();
    setInput("");
    await submitQuery(text, true);
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white border border-slate-200 rounded-2xl max-w-lg w-full h-[600px] flex flex-col shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="p-4 border-b border-slate-100 flex items-center justify-between bg-gradient-to-r from-sky-50 via-white to-teal-50">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-sky-100 text-sky-600 border border-sky-200 flex items-center justify-center">
              <Bot className="w-5 h-5 text-sky-600" />
            </div>
            <div>
              <h3 className="font-bold text-slate-900 text-sm flex items-center gap-1.5">
                RailGuard AI Assistant <Sparkles className="w-3.5 h-3.5 text-purple-600" />
              </h3>
              <p className="text-[10px] text-emerald-700 font-semibold flex items-center gap-1">
                <ShieldCheck className="w-3 h-3" /> Grounded on Verified Railway Records
              </p>
            </div>
          </div>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={handleReset}
              aria-label="Reset conversation"
              title="Reset conversation"
              className="p-1.5 rounded-lg text-slate-500 hover:text-sky-700 hover:bg-sky-50 transition-colors"
            >
              <RotateCcw className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close Assistant"
              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 transition-colors"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-4 space-y-4 bg-slate-50/50">
          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex gap-2.5 ${msg.sender === "user" ? "flex-row-reverse" : ""}`}
            >
              <div
                className={`w-7 h-7 rounded-full flex items-center justify-center shrink-0 border ${
                  msg.sender === "user"
                    ? "bg-sky-600 border-sky-700 text-white"
                    : msg.isError
                    ? "bg-amber-100 border-amber-300 text-amber-700"
                    : "bg-white border-slate-200 text-slate-700 shadow-2xs"
                }`}
              >
                {msg.sender === "user" ? (
                  <User className="w-3.5 h-3.5" />
                ) : msg.isError ? (
                  <AlertTriangle className="w-3.5 h-3.5" />
                ) : (
                  <Bot className="w-3.5 h-3.5 text-sky-600" />
                )}
              </div>
              <div
                className={`max-w-[82%] p-3 rounded-2xl text-xs leading-relaxed ${
                  msg.sender === "user"
                    ? "bg-sky-600 text-white rounded-tr-none shadow-xs"
                    : msg.isError
                    ? "bg-amber-50 border border-amber-200 text-slate-800 rounded-tl-none shadow-xs"
                    : "bg-white border border-slate-200/80 text-slate-800 rounded-tl-none shadow-xs"
                }`}
              >
                <p className="whitespace-pre-wrap">{msg.text || (isStreaming ? "..." : "")}</p>

                {(() => {
                  const tools = msg.tools || [];
                  let sourceText: string | null = null;
                  if (tools.includes("railway_telemetry_lookup") || tools.includes("get_live_railway_telemetry")) {
                    sourceText = "Source: Verified Railway Telemetry & Directory";
                  } else if (tools.includes("get_cached_railway_telemetry")) {
                    sourceText = "Source: Cached Verified Railway Telemetry";
                  } else if (tools.includes("get_verified_schedule_catalogue")) {
                    sourceText = "Source: Railway Schedule Directory (Live telemetry unavailable or not requested)";
                  } else if (tools.includes("get_destination_discovery_provider")) {
                    sourceText = "Source: Destination Knowledge & Station Directory";
                  } else if (tools.includes("get_emergency_directory")) {
                    sourceText = "Source: Verified Railway Safety Directory (139 / 112)";
                  }
                  if (!sourceText) return null;
                  return (
                    <div className="mt-2 pt-2 border-t border-slate-100 text-[10px] text-slate-500 flex items-center gap-1">
                      <ShieldCheck className="w-3 h-3 text-emerald-600 shrink-0" />
                      <span>{sourceText}</span>
                    </div>
                  );
                })()}

                {msg.sender === "assistant" && (msg.usedLocalLlm || msg.usedExternalLlm) && msg.modelUsed && (
                  <div className="mt-1.5 text-[10px] text-purple-700 font-medium flex items-center gap-1">
                    <Sparkles className="w-2.5 h-2.5" />
                    <span>
                      {msg.usedLocalLlm
                        ? `Local Ollama (${msg.modelUsed})`
                        : `OpenRouter (${msg.modelUsed})`}
                    </span>
                  </div>
                )}

                {msg.isError && msg.retryPrompt && (
                  <div className="mt-2 pt-2 border-t border-amber-200/70">
                    <button
                      type="button"
                      onClick={() => submitQuery(msg.retryPrompt!, false)}
                      className="inline-flex items-center gap-1 text-[11px] font-bold text-amber-800 hover:text-amber-950"
                    >
                      <RefreshCw className="w-3 h-3" /> Retry Request
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}

          {isLoading && (
            <div className="flex items-center gap-2 text-xs text-slate-500 pl-2">
              <Loader2 className="w-3.5 h-3.5 animate-spin text-sky-600" />
              <span>Checking verified railway records &amp; drafting response...</span>
            </div>
          )}

          <div ref={endOfMessagesRef} />
        </div>

        {/* Suggested Travel Prompts */}
        {messages.length <= 2 && !isLoading && (
          <div className="px-3 py-2 border-t border-slate-100 bg-slate-50/80 flex items-center gap-1.5 overflow-x-auto">
            {suggestedPrompts.map((q) => (
              <button
                key={q}
                type="button"
                onClick={() => submitQuery(q, true)}
                className="shrink-0 text-[11px] font-medium px-2.5 py-1 rounded-full bg-white border border-slate-200 text-slate-700 hover:border-sky-400 hover:text-sky-700 transition-colors"
              >
                {q}
              </button>
            ))}
          </div>
        )}

        {/* Input */}
        <form onSubmit={handleSend} className="p-3 border-t border-slate-100 flex gap-2 bg-white">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about delays, coach layout, stations..."
            className="flex-1 bg-slate-50 border border-slate-200 rounded-xl px-3.5 py-2 text-xs text-slate-900 placeholder-slate-400 focus:outline-none focus:bg-white focus:border-sky-500"
          />
          <button
            type="submit"
            disabled={!input.trim() || isLoading}
            aria-label="Send message"
            className="p-2.5 rounded-xl bg-sky-600 hover:bg-sky-700 text-white disabled:opacity-50 transition-colors shadow-xs"
          >
            <Send className="w-4 h-4" />
          </button>
        </form>
      </div>
    </div>
  );
}
