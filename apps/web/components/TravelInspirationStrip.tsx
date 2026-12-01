"use client";

import React, { useEffect, useState } from "react";
import { Camera, Compass, ExternalLink, Train } from "lucide-react";
import { HeroMediaItem, getRailwayGallery } from "@/lib/api";
import { MediaImage } from "./ui/MediaImage";
import { Card } from "./ui/Card";

interface TravelInspirationStripProps {
  onExploreSection?: (section: string) => void;
  title?: string;
  subtitle?: string;
}

export function TravelInspirationStrip({
  onExploreSection,
  title = "Scenic Rail & Rolling Stock Showcase",
  subtitle = "Explore iconic Indian Railways corridors, semi-high-speed trains, and heritage stations with verified Wikimedia attribution.",
}: TravelInspirationStripProps) {
  const [items, setItems] = useState<HeroMediaItem[]>([]);
  const [attributionSummary, setAttributionSummary] = useState<string>("");
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getRailwayGallery()
      .then((res) => {
        if (!cancelled && res && Array.isArray(res.items)) {
          setItems(res.items);
          setAttributionSummary(res.attribution_summary || "");
        }
      })
      .catch(() => {})
      .finally(() => {
        if (!cancelled) setLoaded(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (!loaded || items.length === 0) {
    return null;
  }

  return (
    <Card variant="elevated" className="p-5 sm:p-6 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <div className="flex items-center gap-2 text-xs font-bold text-orange-600 uppercase tracking-wider">
            <Compass className="w-4 h-4" />
            <span>Railway Travel Inspiration</span>
          </div>
          <h3 className="text-lg font-extrabold text-slate-900 mt-0.5">{title}</h3>
          <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>
        </div>
        {attributionSummary && (
          <span className="inline-flex items-center gap-1.5 text-[10px] font-medium text-slate-500 bg-slate-50 border border-slate-200 px-2.5 py-1 rounded-full shrink-0">
            <Camera className="w-3 h-3 text-sky-600" />
            Wikimedia Commons Licensed Media
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
        {items.slice(0, 4).map((item) => (
          <div
            key={`${item.section}-${item.title}`}
            className="group rounded-2xl border border-slate-200 bg-white overflow-hidden shadow-xs hover:shadow-md hover:border-sky-300 transition-all flex flex-col"
          >
            <MediaImage
              media={item.media}
              fallbackType="train"
              title={item.title}
              className="h-36 w-full rounded-none border-0"
              showAttribution
            />
            <div className="p-3.5 flex-1 flex flex-col justify-between gap-2">
              <div>
                <span className="inline-flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-sky-700 bg-sky-50 px-2 py-0.5 rounded-md border border-sky-100">
                  <Train className="w-3 h-3" />
                  {item.headline_tag}
                </span>
                <h4 className="text-sm font-extrabold text-slate-900 mt-1.5 line-clamp-1">
                  {item.title}
                </h4>
                <p className="text-xs text-slate-600 mt-1 line-clamp-2 leading-relaxed">
                  {item.caption}
                </p>
              </div>

              <div className="flex items-center justify-between pt-2 border-t border-slate-100">
                {onExploreSection ? (
                  <button
                    type="button"
                    onClick={() => onExploreSection(item.section)}
                    className="text-xs font-bold text-sky-700 hover:text-sky-900 transition-colors"
                  >
                    Explore Route →
                  </button>
                ) : (
                  <span className="text-[10px] text-slate-400">Curated Corridor</span>
                )}
                {item.media.source_page_url && (
                  <a
                    href={item.media.source_page_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-[10px] text-slate-500 hover:text-sky-700 inline-flex items-center gap-0.5"
                  >
                    Source <ExternalLink className="w-2.5 h-2.5" />
                  </a>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>
    </Card>
  );
}
