"use client";

import React, { useState, useEffect, useRef } from "react";
import {
  Layers,
  Sparkles,
  Zap,
  DoorOpen,
  Info,
  Maximize2,
  Eye,
  CheckCircle2,
  RotateCw,
  ZoomIn,
  ZoomOut,
  Compass,
  Train,
  Crosshair,
} from "lucide-react";
import { PhotographicHero } from "./ui/PhotographicHero";

interface CoachExplorerProps {
  coachNumber?: string;
  myBerthNumber?: number;
}

export function CoachExplorer({
  coachNumber = "B4",
  myBerthNumber = 34,
}: CoachExplorerProps) {
  const [viewMode, setViewMode] = useState<"EXTERIOR" | "INTERIOR" | "2D">("EXTERIOR");
  const [selectedCoach, setSelectedCoach] = useState<string>(coachNumber);
  const [selectedBerth, setSelectedBerth] = useState<number>(myBerthNumber);

  // 3D Camera and Orbit State
  const [rotationAngle, setRotationAngle] = useState(25);
  const [pitchAngle, setPitchAngle] = useState(15);
  const [zoomLevel, setZoomLevel] = useState(1.0);
  const [isAutoRotating, setIsAutoRotating] = useState(false);

  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const coachSequence = [
    { code: "WAP-7", name: "Electric Locomotive", type: "Engine", isLoco: true },
    { code: "EOG-1", name: "End-on-Generation Van", type: "Power Car" },
    { code: "B1", name: "AC 3-Tier Economy", type: "3AC" },
    { code: "B2", name: "AC 3-Tier Economy", type: "3AC" },
    { code: "B3", name: "AC 3-Tier Economy", type: "3AC" },
    { code: "B4", name: "AC 3-Tier Economy", type: "3AC", isBooked: true },
    { code: "B5", name: "AC 3-Tier Economy", type: "3AC" },
    { code: "B6", name: "AC 3-Tier Economy", type: "3AC" },
    { code: "PC", name: "Pantry Car", type: "Pantry" },
    { code: "M1", name: "AC 3-Tier Standard", type: "3AC" },
    { code: "A1", name: "AC 2-Tier Executive", type: "2AC" },
    { code: "H1", name: "AC First Class", type: "1AC" },
  ];

  // Generate 72-berth LHB AC 3-Tier matrix
  const berths = Array.from({ length: 72 }, (_, i) => {
    const num = i + 1;
    const idx = (num - 1) % 8;
    const types = ["LOWER", "MIDDLE", "UPPER", "LOWER", "MIDDLE", "UPPER", "SIDE_LOWER", "SIDE_UPPER"];
    return {
      number: num,
      type: types[idx],
      cabin: Math.floor((num - 1) / 8) + 1,
      isMyBerth: num === myBerthNumber,
    };
  });

  const activeBerthInfo = berths.find((b) => b.number === selectedBerth) || berths[0];

  // Auto-rotation effect
  useEffect(() => {
    if (!isAutoRotating) return;
    const interval = setInterval(() => {
      setRotationAngle((prev) => (prev + 1) % 360);
    }, 40);
    return () => clearInterval(interval);
  }, [isAutoRotating]);

  // Render 3D Canvas Projection
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    let ctx: CanvasRenderingContext2D | null = null;
    try {
      ctx = canvas.getContext("2d");
    } catch {
      return;
    }
    if (!ctx) return;

    const width = canvas.width;
    const height = canvas.height;
    ctx.clearRect(0, 0, width, height);

    const cx = width / 2;
    const cy = height / 2;
    const rad = (rotationAngle * Math.PI) / 180;
    const cosR = Math.cos(rad);
    const sinR = Math.sin(rad);

    if (viewMode === "EXTERIOR") {
      // 1. Draw 3D Ground & Track Grid
      ctx.strokeStyle = "rgba(75, 85, 99, 0.4)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(cx - 240, cy + 90);
      ctx.lineTo(cx + 240, cy + 90);
      ctx.moveTo(cx - 220, cy + 110);
      ctx.lineTo(cx + 260, cy + 110);
      ctx.stroke();

      // Track Sleepers
      for (let x = -200; x <= 220; x += 35) {
        ctx.beginPath();
        ctx.moveTo(cx + x - 10, cy + 85);
        ctx.lineTo(cx + x + 15, cy + 115);
        ctx.strokeStyle = "rgba(107, 114, 128, 0.3)";
        ctx.stroke();
      }

      // 2. Projected 3D LHB Coach Body
      const isBooked = selectedCoach === coachNumber;
      const coachLength = 260 * zoomLevel;
      const coachHeight = 95 * zoomLevel;
      const coachDepth = 70 * zoomLevel;

      // Front Face
      const f1 = { x: cx - (coachLength / 2) * cosR, y: cy - coachHeight / 2 + (pitchAngle - 15) };
      const f2 = { x: cx + (coachLength / 2) * cosR, y: cy - coachHeight / 2 + (pitchAngle - 15) };
      const f3 = { x: cx + (coachLength / 2) * cosR + sinR * 40, y: cy + coachHeight / 2 };
      const f4 = { x: cx - (coachLength / 2) * cosR + sinR * 40, y: cy + coachHeight / 2 };

      // Fill Front Body
      const grad = ctx.createLinearGradient(f1.x, f1.y, f3.x, f3.y);
      if (isBooked) {
        grad.addColorStop(0, "#1d4ed8");
        grad.addColorStop(1, "#1e3a8a");
      } else {
        grad.addColorStop(0, "#334155");
        grad.addColorStop(1, "#1e293b");
      }

      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.moveTo(f1.x, f1.y);
      ctx.lineTo(f2.x, f2.y);
      ctx.lineTo(f3.x, f3.y);
      ctx.lineTo(f4.x, f4.y);
      ctx.closePath();
      ctx.fill();

      ctx.strokeStyle = isBooked ? "#60a5fa" : "#64748b";
      ctx.lineWidth = isBooked ? 3 : 1.5;
      ctx.stroke();

      // Windows Strip
      ctx.fillStyle = "#0f172a";
      const winW = Math.max(coachLength - 60, 20);
      ctx.fillRect(cx - winW / 2, cy - 12, winW, 26);

      // Window Glass Highlights
      ctx.fillStyle = "rgba(147, 197, 253, 0.25)";
      for (let w = -winW / 2 + 8; w < winW / 2 - 20; w += 36) {
        ctx.fillRect(cx + w, cy - 8, 24, 18);
      }

      // Roof Curves
      ctx.fillStyle = isBooked ? "#2563eb" : "#475569";
      ctx.beginPath();
      ctx.ellipse(cx, cy - coachHeight / 2 + (pitchAngle - 15), (coachLength / 2) * Math.abs(cosR), 14 * zoomLevel, 0, 0, Math.PI * 2);
      ctx.fill();

      // Coach Identification Label
      ctx.fillStyle = "#ffffff";
      ctx.font = "bold 14px monospace";
      ctx.textAlign = "center";
      ctx.fillText(`LHB COACH ${selectedCoach}`, cx, cy + 24);

      if (isBooked) {
        ctx.fillStyle = "#93c5fd";
        ctx.font = "bold 11px sans-serif";
        ctx.fillText("★ YOUR BOOKED COACH ★", cx, cy - 25);
      }

      // Bogies / Wheels
      ctx.fillStyle = "#111827";
      ctx.beginPath();
      ctx.arc(cx - (coachLength / 2) * 0.6, cy + coachHeight / 2 + 18, 16 * zoomLevel, 0, Math.PI * 2);
      ctx.arc(cx + (coachLength / 2) * 0.6, cy + coachHeight / 2 + 18, 16 * zoomLevel, 0, Math.PI * 2);
      ctx.fill();
    } else if (viewMode === "INTERIOR") {
      // 3D Interior Cabin Cutaway
      const cutawayW = 320 * zoomLevel;
      const cutawayH = 140 * zoomLevel;

      // Interior floor
      ctx.fillStyle = "#0f172a";
      ctx.fillRect(cx - cutawayW / 2, cy - cutawayH / 2, cutawayW, cutawayH);
      ctx.strokeStyle = "#1e3a8a";
      ctx.lineWidth = 2;
      ctx.strokeRect(cx - cutawayW / 2, cy - cutawayH / 2, cutawayW, cutawayH);

      // 9 Cabins Division
      const cabinWidth = cutawayW / 9;
      for (let i = 0; i < 9; i++) {
        const cX = cx - cutawayW / 2 + i * cabinWidth;
        ctx.strokeStyle = "rgba(75, 85, 99, 0.4)";
        ctx.strokeRect(cX, cy - cutawayH / 2, cabinWidth, cutawayH);

        const cabinNumber = i + 1;
        const isMyCabin = Math.floor((myBerthNumber - 1) / 8) + 1 === cabinNumber;

        if (isMyCabin) {
          ctx.fillStyle = "rgba(37, 99, 235, 0.25)";
          ctx.fillRect(cX, cy - cutawayH / 2, cabinWidth, cutawayH);

          ctx.fillStyle = "#60a5fa";
          ctx.font = "bold 10px sans-serif";
          ctx.textAlign = "center";
          ctx.fillText(`CABIN ${cabinNumber}`, cX + cabinWidth / 2, cy - cutawayH / 2 + 16);
          ctx.fillText(`★ Berth ${myBerthNumber}`, cX + cabinWidth / 2, cy + 20);
        } else {
          ctx.fillStyle = "#64748b";
          ctx.font = "9px sans-serif";
          ctx.textAlign = "center";
          ctx.fillText(`C${cabinNumber}`, cX + cabinWidth / 2, cy - cutawayH / 2 + 14);
        }
      }

      // Front & Rear Door Tags
      ctx.fillStyle = "#f59e0b";
      ctx.font = "bold 10px sans-serif";
      ctx.textAlign = "left";
      ctx.fillText("🚪 Front Entry / Washroom", cx - cutawayW / 2 + 8, cy + cutawayH / 2 - 8);
      ctx.textAlign = "right";
      ctx.fillText("Rear Washroom 🚪", cx + cutawayW / 2 - 8, cy + cutawayH / 2 - 8);
    }
  }, [viewMode, selectedCoach, rotationAngle, pitchAngle, zoomLevel, myBerthNumber, coachNumber]);

  return (
    <div className="space-y-6">
      <PhotographicHero
        section="coach"
        compact
        eyebrow="LHB & ICF Rolling Stock"
        title="Explore Coach Cabins, Berths & Safety Exits"
        subtitle="Visual 3D coach inspection and accessible 2D berth orientation chart for Indian Railways accommodations."
      />

      {/* Header and Controls */}
      <div className="p-6 rounded-2xl bg-gradient-to-br from-sky-50 via-white to-teal-50/70 border border-sky-200 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-xs font-bold text-sky-700 uppercase tracking-wider mb-1">
            <Layers className="w-4 h-4 text-sky-600" />
            <span>Interactive 3D Train & Coach Explorer • Schematic Diagram</span>
          </div>
          <h2 className="text-2xl font-black text-slate-900 tracking-tight">
            Coach {selectedCoach} • LHB AC 3-Tier
          </h2>
          <p className="text-xs text-slate-600 mt-1">
            Assigned / Selected Accommodation: <strong className="text-sky-700 font-mono">Coach {coachNumber}, Berth {myBerthNumber} ({activeBerthInfo.type})</strong>
          </p>
        </div>

        {/* 3-Way Mode Switcher: Exterior 3D, Interior 3D, Accessible 2D */}
        <div className="flex items-center gap-1.5 p-1 rounded-xl bg-slate-100 border border-slate-200 text-xs font-semibold">
          <button
            onClick={() => setViewMode("EXTERIOR")}
            className={`px-3 py-1.5 rounded-lg transition-all ${
              viewMode === "EXTERIOR"
                ? "bg-sky-600 text-white shadow-sm"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Exterior 3D Rake
          </button>
          <button
            onClick={() => setViewMode("INTERIOR")}
            className={`px-3 py-1.5 rounded-lg transition-all ${
              viewMode === "INTERIOR"
                ? "bg-sky-600 text-white shadow-sm"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Interior 3D Coach
          </button>
          <button
            onClick={() => setViewMode("2D")}
            className={`px-3 py-1.5 rounded-lg transition-all ${
              viewMode === "2D"
                ? "bg-sky-600 text-white shadow-sm"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Accessible 2D Map
          </button>
        </div>
      </div>

      {/* Main 3D Canvas Visualizer Area */}
      {viewMode !== "2D" ? (
        <div className="p-6 rounded-2xl bg-white border border-slate-200 shadow-sm space-y-4">
          {/* Coach Rake Sequence Selector (For Exterior View) */}
          {viewMode === "EXTERIOR" && (
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs text-slate-500">
                <span className="font-bold text-slate-800 uppercase tracking-wider flex items-center gap-1.5">
                  <Train className="w-3.5 h-3.5 text-sky-600" /> Train Formation Rake Sequence (Schematic)
                </span>
                <span>Tap any coach to inspect</span>
              </div>
              <div className="flex items-center gap-2 overflow-x-auto pb-2">
                {coachSequence.map((c) => {
                  const isBooked = c.code === coachNumber;
                  const isSelected = c.code === selectedCoach;
                  return (
                    <button
                      key={c.code}
                      onClick={() => setSelectedCoach(c.code)}
                      className={`px-3 py-2 rounded-xl text-xs font-mono font-bold shrink-0 transition-all border ${
                        isBooked
                          ? "bg-sky-600 text-white border-sky-600 shadow-sm scale-105"
                          : isSelected
                          ? "bg-sky-50 text-sky-800 border-sky-400"
                          : "bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100"
                      }`}
                    >
                      <div>{c.code}</div>
                      <div className="text-[9px] font-normal opacity-80">{c.type}</div>
                      {isBooked && <div className="text-[8px] text-sky-100 mt-0.5">★ Booked</div>}
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* Interactive 3D Projection Canvas */}
          <div className="w-full h-80 bg-gradient-to-b from-slate-800 to-slate-900 rounded-xl border border-slate-300 relative flex flex-col items-center justify-center p-2 overflow-hidden">
            <div className="absolute top-3 left-4 flex items-center gap-2 text-xs text-slate-300 z-10">
              <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse"></span>
              <span>
                {viewMode === "EXTERIOR" ? "3D LHB Exterior Projection • Standard IR Livery" : "3D Cabin Cutaway • Schematic"}
              </span>
            </div>

            <canvas
              ref={canvasRef}
              width={700}
              height={300}
              className="w-full h-full cursor-grab active:cursor-grabbing"
              onMouseDown={(e) => {
                const startX = e.clientX;
                const handleMove = (ev: MouseEvent) => {
                  const dx = ev.clientX - startX;
                  setRotationAngle((prev) => (prev + dx * 0.4) % 360);
                };
                const handleUp = () => {
                  window.removeEventListener("mousemove", handleMove);
                  window.removeEventListener("mouseup", handleUp);
                };
                window.addEventListener("mousemove", handleMove);
                window.addEventListener("mouseup", handleUp);
              }}
            />

            {/* Orbit & Camera Controls */}
            <div className="absolute bottom-3 right-4 flex items-center gap-2 z-10">
              <button
                onClick={() => setZoomLevel((z) => Math.min(z + 0.15, 1.8))}
                className="p-1.5 rounded-lg bg-white/90 hover:bg-white text-slate-700 border border-slate-200 text-xs flex items-center gap-1 shadow-xs"
                title="Zoom In"
              >
                <ZoomIn className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={() => setZoomLevel((z) => Math.max(z - 0.15, 0.6))}
                className="p-1.5 rounded-lg bg-white/90 hover:bg-white text-slate-700 border border-slate-200 text-xs flex items-center gap-1 shadow-xs"
                title="Zoom Out"
              >
                <ZoomOut className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={() => setIsAutoRotating((r) => !r)}
                className={`p-1.5 rounded-lg border text-xs flex items-center gap-1 shadow-xs ${
                  isAutoRotating ? "bg-sky-600 text-white border-sky-600" : "bg-white/90 text-slate-700 border-slate-200"
                }`}
                title="Auto 360 Rotation"
              >
                <RotateCw className="w-3.5 h-3.5" /> 360° Orbit
              </button>
              <button
                onClick={() => {
                  setRotationAngle(25);
                  setPitchAngle(15);
                  setZoomLevel(1.0);
                }}
                className="p-1.5 rounded-lg bg-white/90 hover:bg-white text-slate-700 border border-slate-200 text-xs shadow-xs"
              >
                Reset View
              </button>
            </div>

            {/* Find My Berth Quick Focus Button */}
            {viewMode === "INTERIOR" && (
              <div className="absolute top-3 right-4 z-10">
                <button
                  onClick={() => setSelectedBerth(myBerthNumber)}
                  className="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-700 text-white text-xs font-bold flex items-center gap-1.5 shadow-lg"
                >
                  <Crosshair className="w-3.5 h-3.5" /> Find My Berth {myBerthNumber}
                </button>
              </div>
            )}
          </div>

          <p className="text-[11px] text-slate-500 text-center">
            SCHEMATIC ORIENTATION DIAGRAM: 3D view illustrates standard LHB coach geometry. Actual train coach order and platform halting direction may vary — verify on station displays.
          </p>
        </div>
      ) : (
        /* Accessible 2D Layout Grid Fallback */
        <div className="p-6 rounded-2xl bg-white border border-slate-200 shadow-xs space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
            <span className="font-bold text-slate-900">Full Coach 72-Berth Layout Grid (Schematic)</span>
            <div className="flex items-center gap-3">
              <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded bg-sky-600"></span> Highlighted Berth</span>
              <span className="flex items-center gap-1.5"><span className="w-3 h-3 rounded bg-slate-100 border border-slate-300"></span> Other Berth</span>
            </div>
          </div>

          <div className="grid grid-cols-6 sm:grid-cols-12 gap-2 text-center text-xs">
            {berths.map((b) => (
              <button
                key={b.number}
                onClick={() => setSelectedBerth(b.number)}
                className={`p-2.5 rounded-lg border font-mono font-bold transition-all ${
                  b.number === myBerthNumber
                    ? "bg-sky-600 text-white border-sky-600 shadow-sm scale-105"
                    : selectedBerth === b.number
                    ? "bg-sky-100 text-sky-900 border-sky-400"
                    : "bg-slate-50 text-slate-700 border-slate-200 hover:bg-sky-50"
                }`}
              >
                <div>{b.number}</div>
                <div className="text-[9px] font-normal opacity-80">{b.type.slice(0, 2)}</div>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Selected Coach or Berth Detail Card */}
      <div className="p-5 rounded-2xl bg-white border border-slate-200 shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <span className="text-xs font-bold text-sky-600 uppercase tracking-wider">
            {viewMode === "EXTERIOR" ? `Inspecting Coach ${selectedCoach}` : `Inspecting Berth #${activeBerthInfo.number}`}
          </span>
          <h3 className="text-lg font-bold text-slate-900 mt-0.5">
            {viewMode === "EXTERIOR"
              ? `Coach ${selectedCoach} • LHB AC 3-Tier (72 Berths)`
              : `${activeBerthInfo.type} Berth • Cabin ${activeBerthInfo.cabin}`}
          </h3>
          <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-slate-600">
            <span className="flex items-center gap-1 text-emerald-700 font-medium"><Zap className="w-3.5 h-3.5" /> 220V Mobile Charging Socket</span>
            <span>•</span>
            <span>LHB Panoramic Window</span>
            <span>•</span>
            <span>Washrooms at Both Ends</span>
            <span>•</span>
            <span>Emergency Exit Windows: Cabins 4 & 5</span>
          </div>
        </div>

        {((viewMode === "EXTERIOR" && selectedCoach === coachNumber) ||
          (viewMode !== "EXTERIOR" && activeBerthInfo.number === myBerthNumber)) && (
          <div className="px-3 py-1.5 rounded-lg bg-sky-50 border border-sky-200 text-sky-800 text-xs font-semibold flex items-center gap-2 shrink-0">
            <CheckCircle2 className="w-4 h-4 text-sky-600" />
            <span>Selected Berth Reference</span>
          </div>
        )}
      </div>
    </div>
  );
}
