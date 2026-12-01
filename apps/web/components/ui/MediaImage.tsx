"use client";

import React, { useState } from "react";
import { ImageOff, Train, MapPin, Camera, ExternalLink } from "lucide-react";
import { MediaAttribution } from "@/lib/api";

interface MediaImageProps {
  media?: MediaAttribution | null;
  fallbackType?: "train" | "destination" | "attraction";
  title?: string;
  className?: string;
  showAttribution?: boolean;
}

export function MediaImage({
  media,
  fallbackType = "destination",
  title = "RailGuard Visual",
  className = "h-44 w-full",
  showAttribution = true,
}: MediaImageProps) {
  const [hasError, setHasError] = useState(false);

  const imgSrc = media?.thumbnail_url || media?.image_url;
  const canRenderVerifiedPhoto = Boolean(media?.is_verified_photo && imgSrc && !hasError);

  return (
    <div className={`relative overflow-hidden rounded-xl bg-slate-100 border border-slate-200/70 ${className}`}>
      {canRenderVerifiedPhoto ? (
        <>
          <img
            src={imgSrc!}
            alt={media?.alt_text || title}
            loading="lazy"
            decoding="async"
            onError={() => setHasError(true)}
            className="w-full h-full object-cover transition-transform duration-500 hover:scale-105"
          />
          {showAttribution && (
            <div className="absolute bottom-0 inset-x-0 bg-gradient-to-t from-slate-900/75 via-slate-900/40 to-transparent px-2.5 py-2 flex items-center justify-between gap-2 text-[10px] text-white/95">
              <span className="truncate flex items-center gap-1 font-medium">
                <Camera className="w-3 h-3 text-sky-300 shrink-0" />
                {media?.source_name}
                {media?.license_name ? ` • ${media.license_name}` : ""}
              </span>
              {media?.source_page_url && (
                <a
                  href={media.source_page_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={(e) => e.stopPropagation()}
                  className="text-sky-200 hover:text-white shrink-0 inline-flex items-center gap-0.5"
                  title="Inspect source attribution"
                >
                  <ExternalLink className="w-2.5 h-2.5" />
                </a>
              )}
            </div>
          )}
        </>
      ) : (
        <div
          className={`w-full h-full flex flex-col items-center justify-center p-4 text-center ${
            fallbackType === "train"
              ? "bg-gradient-to-br from-sky-50 via-white to-teal-50"
              : fallbackType === "attraction"
              ? "bg-gradient-to-br from-amber-50 via-white to-orange-50"
              : "bg-gradient-to-br from-sky-50 via-slate-50 to-emerald-50"
          }`}
        >
          <div
            className={`w-11 h-11 rounded-2xl flex items-center justify-center mb-2 border shadow-2xs ${
              fallbackType === "train"
                ? "bg-sky-100/80 text-sky-600 border-sky-200"
                : fallbackType === "attraction"
                ? "bg-orange-100/80 text-orange-600 border-orange-200"
                : "bg-teal-100/80 text-teal-600 border-teal-200"
            }`}
          >
            {fallbackType === "train" ? (
              <Train className="w-5 h-5" />
            ) : fallbackType === "attraction" ? (
              <ImageOff className="w-5 h-5" />
            ) : (
              <MapPin className="w-5 h-5" />
            )}
          </div>
          <p className="text-[11px] font-bold text-slate-700 line-clamp-1 max-w-[90%]">{title}</p>
          <span className="mt-1 inline-block text-[9px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded-full bg-white/80 text-slate-500 border border-slate-200">
            Neutral Visual Placeholder
          </span>
        </div>
      )}
    </div>
  );
}
