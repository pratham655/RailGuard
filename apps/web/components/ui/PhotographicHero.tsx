"use client";

import React, { useEffect, useState } from "react";
import { Camera, ExternalLink, Info, Train } from "lucide-react";
import { HeroMediaItem, getHeroMedia } from "@/lib/api";

export type HeroSectionKey =
  | "dashboard"
  | "discovery"
  | "planner"
  | "tracking"
  | "destinations"
  | "coach"
  | "station";

interface PhotographicHeroProps {
  section: HeroSectionKey;
  eyebrow?: string;
  title: React.ReactNode;
  subtitle?: React.ReactNode;
  disclaimer?: string;
  initialHero?: HeroMediaItem | null;
  compact?: boolean;
  className?: string;
  children?: React.ReactNode;
}

export function PhotographicHero({
  section,
  eyebrow,
  title,
  subtitle,
  disclaimer,
  initialHero = null,
  compact = false,
  className = "",
  children,
}: PhotographicHeroProps) {
  const [heroData, setHeroData] = useState<HeroMediaItem | null>(initialHero);
  const [imgError, setImgError] = useState(false);

  useEffect(() => {
    if (initialHero) {
      setHeroData(initialHero);
      return;
    }
    let cancelled = false;
    setImgError(false);
    getHeroMedia(section)
      .then((item) => {
        if (!cancelled && item) {
          setHeroData(item);
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [section, initialHero]);

  const photoUrl = heroData?.media?.image_url || heroData?.media?.thumbnail_url;
  const hasVerifiedPhoto = Boolean(heroData?.media?.is_verified_photo && photoUrl && !imgError);
  const displayDisclaimer = disclaimer || heroData?.disclaimer;

  return (
    <section
      className={`relative rounded-3xl overflow-hidden shadow-lg border border-slate-200/40 ${
        compact ? "p-5 sm:p-6" : "p-6 sm:p-8"
      } ${
        hasVerifiedPhoto
          ? "bg-slate-900 text-white"
          : "bg-gradient-to-br from-sky-800 via-sky-700 to-teal-700 text-white"
      } ${className}`}
    >
      {/* Background Railway Photography (when verified by backend Wikimedia provider) */}
      {hasVerifiedPhoto ? (
        <>
          <img
            src={photoUrl!}
            alt={heroData?.media?.alt_text || "Indian Railways photography"}
            loading="eager"
            decoding="async"
            onError={() => setImgError(true)}
            className="absolute inset-0 w-full h-full object-cover object-center scale-105 opacity-75 transition-opacity duration-700"
          />
          {/* Deep readable scrim ensuring crisp contrast for white typography */}
          <div
            aria-hidden="true"
            className="absolute inset-0 bg-gradient-to-r from-slate-950/90 via-slate-900/75 to-slate-950/45"
          />
        </>
      ) : (
        /* Clean architectural gradient backdrop when external Wikimedia is unreachable offline */
        <div
          aria-hidden="true"
          className="absolute inset-0 opacity-20 pointer-events-none"
          style={{
            backgroundImage:
              "radial-gradient(circle at 82% 22%, rgba(255,255,255,0.45), transparent 40%), linear-gradient(120deg, rgba(255,255,255,0.12) 0%, transparent 60%)",
          }}
        />
      )}

      {/* Foreground Hero Content */}
      <div className="relative z-10 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/15 backdrop-blur-sm border border-white/25 text-[11px] font-bold uppercase tracking-wider text-sky-50">
            <Train className="w-3.5 h-3.5 text-orange-300 shrink-0" />
            <span>{eyebrow || heroData?.headline_tag || "Indian Railways Intelligence"}</span>
          </div>

          {hasVerifiedPhoto && heroData?.media && (
            <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-slate-950/65 backdrop-blur-sm border border-white/15 text-[10px] text-slate-200">
              <Camera className="w-3 h-3 text-sky-300 shrink-0" />
              <span className="truncate max-w-[200px]">
                {heroData.media.attribution_text || heroData.media.source_name}
              </span>
              {heroData.media.source_page_url && (
                <a
                  href={heroData.media.source_page_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sky-300 hover:text-white inline-flex items-center"
                  title={`License: ${heroData.media.license_name || "Wikimedia Commons"}`}
                  aria-label="Inspect photo source and license"
                >
                  <ExternalLink className="w-2.5 h-2.5" />
                </a>
              )}
            </div>
          )}
        </div>

        <div className="max-w-3xl">
          <div className={compact ? "text-xl sm:text-2xl font-extrabold tracking-tight text-white" : "text-2xl sm:text-3xl font-extrabold tracking-tight text-white"}>
            {title}
          </div>
          {subtitle && (
            <p className="text-xs sm:text-sm text-sky-100 mt-1.5 leading-relaxed max-w-2xl">
              {subtitle}
            </p>
          )}
        </div>

        {children && <div className="pt-1">{children}</div>}

        {displayDisclaimer && (
          <p className="inline-flex items-center gap-1.5 text-[10px] text-sky-100/80 bg-slate-950/35 px-2.5 py-1 rounded-lg border border-white/10">
            <Info className="w-3 h-3 text-sky-300 shrink-0" />
            <span>{displayDisclaimer}</span>
          </p>
        )}
      </div>
    </section>
  );
}
