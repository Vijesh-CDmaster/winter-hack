"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import type { Responder, RiskLevel } from "@/lib/types";
import { riskHex } from "./risk-badge";

interface MapItem {
  household: {
    household_id: string;
    display_label: string;
    latitude: number;
    longitude: number;
    feeder_id: string;
    power_available: boolean | null;
  };
  prediction: {
    risk_level: RiskLevel;
    t_danger_p10_min: number | null;
  } | null;
}

/**
 * Dual-mode district risk map:
 *  - Default: Offline-safe icy-blue vector map with blue-to-orange outage heatmap,
 *    pulsing Urgent/Critical pins, and responder unit badges.
 *  - Live MapLibre GL toggle: Mounts `maplibre-gl` with OpenFreeMap light tiles +
 *    GeoJSON heatmap layer when online (falls back cleanly if tiles unreachable).
 */
export function RiskMap({
  items,
  responders,
  selectedId,
  activeOutageFeeders,
  onSelect,
}: {
  items: MapItem[];
  responders: Responder[];
  selectedId: string | null;
  activeOutageFeeders: string[];
  onSelect: (householdId: string) => void;
}) {
  const [useMapLibre, setUseMapLibre] = useState(false);
  const [mlError, setMlError] = useState<string | null>(null);
  const mapContainerRef = useRef<HTMLDivElement | null>(null);

  const bounds = useMemo(() => {
    const lats = items.map((i) => i.household.latitude);
    const lons = items.map((i) => i.household.longitude);
    if (!lats.length) return { minLat: 44.94, maxLat: 45.02, minLon: -93.32, maxLon: -93.21 };
    const pad = 0.006;
    return {
      minLat: Math.min(...lats) - pad,
      maxLat: Math.max(...lats) + pad,
      minLon: Math.min(...lons) - pad,
      maxLon: Math.max(...lons) + pad,
    };
  }, [items]);

  const toXY = (lat: number, lon: number) => {
    const x = ((lon - bounds.minLon) / Math.max(0.001, bounds.maxLon - bounds.minLon)) * 100;
    const y = (1 - (lat - bounds.minLat) / Math.max(0.001, bounds.maxLat - bounds.minLat)) * 100;
    return { x, y };
  };

  const outagePoints = useMemo(
    () => items.filter((i) => i.household.power_available === false),
    [items]
  );

  // Optional live MapLibre GL initialization
  useEffect(() => {
    if (!useMapLibre || !mapContainerRef.current) return;
    let mapInstance: any = null;
    let cancelled = false;
    setMlError(null);

    (async () => {
      try {
        const maplibregl = (await import("maplibre-gl")).default;
        await import("maplibre-gl/dist/maplibre-gl.css");
        if (cancelled || !mapContainerRef.current) return;

        const centerLon = (bounds.minLon + bounds.maxLon) / 2;
        const centerLat = (bounds.minLat + bounds.maxLat) / 2;
        mapInstance = new maplibregl.Map({
          container: mapContainerRef.current,
          style: "https://tiles.openfreemap.org/styles/positron",
          center: [centerLon, centerLat],
          zoom: 12.2,
          attributionControl: { compact: true },
        });

        mapInstance.on("error", () => {
          if (!cancelled) setMlError("Online map tiles unavailable — switch back to Vector mode.");
        });

        mapInstance.on("load", () => {
          const features = items.map((it) => ({
            type: "Feature" as const,
            geometry: { type: "Point" as const, coordinates: [it.household.longitude, it.household.latitude] },
            properties: {
              id: it.household.household_id,
              risk: it.prediction?.risk_level || "unknown",
              outage: it.household.power_available === false ? 1 : 0,
            },
          }));
          mapInstance.addSource("households", {
            type: "geojson",
            data: { type: "FeatureCollection", features },
          });
          mapInstance.addLayer({
            id: "outage-heat",
            type: "heatmap",
            source: "households",
            filter: ["==", ["get", "outage"], 1],
            paint: {
              "heatmap-weight": 1,
              "heatmap-intensity": 1.1,
              "heatmap-color": [
                "interpolate",
                ["linear"],
                ["heatmap-density"],
                0,
                "rgba(59,143,217,0)",
                0.4,
                "rgba(59,143,217,0.35)",
                0.8,
                "rgba(240,123,42,0.65)",
                1,
                "rgba(194,24,91,0.8)",
              ],
              "heatmap-radius": 28,
            },
          });
          mapInstance.addLayer({
            id: "hh-pins",
            type: "circle",
            source: "households",
            paint: {
              "circle-radius": 5,
              "circle-stroke-width": 1.2,
              "circle-stroke-color": "#FFFFFF",
              "circle-color": [
                "match",
                ["get", "risk"],
                "critical",
                "#C2185B",
                "urgent",
                "#F07B2A",
                "watch",
                "#E6B422",
                "stable",
                "#3B8FD9",
                "#8A97A8",
              ],
            },
          });
          mapInstance.on("click", "hh-pins", (e: any) => {
            const id = e.features?.[0]?.properties?.id;
            if (id) onSelect(id);
          });
        });
      } catch {
        if (!cancelled) setMlError("WebGL/MapLibre unavailable — using offline vector map.");
      }
    })();

    return () => {
      cancelled = true;
      if (mapInstance) mapInstance.remove();
    };
  }, [useMapLibre, items, bounds, onSelect]);

  return (
    <div className="relative w-full h-full min-h-[380px] rounded-card overflow-hidden border border-border bg-surface-soft shadow-soft">
      {/* Top map overlay badge + MapLibre mode toggle */}
      <div className="absolute top-3 left-3 right-3 flex flex-wrap items-center justify-between gap-2 z-20 pointer-events-none">
        <div className="flex flex-wrap items-center gap-2 pointer-events-auto">
          <span className="px-2.5 py-1 rounded-full bg-surface/92 backdrop-blur border border-border text-xs font-semibold text-navy shadow-sm">
            Northpine Demo District · {items.length} homes
          </span>
          {activeOutageFeeders.length > 0 && (
            <span className="px-2.5 py-1 rounded-full bg-risk-urgent/15 border border-risk-urgent/50 text-xs font-semibold text-[#A8480A] dark:text-risk-urgent">
              Outage heatmap: {activeOutageFeeders.join(", ")}
            </span>
          )}
        </div>
        <button
          type="button"
          onClick={() => setUseMapLibre((v) => !v)}
          className="pointer-events-auto px-2.5 py-1 rounded-full bg-surface/92 backdrop-blur border border-border hover:border-primary text-[11px] font-semibold text-navy shadow-sm"
        >
          {useMapLibre ? "Switch to Vector Map" : "Enable MapLibre Tiles"}
        </button>
      </div>

      {useMapLibre ? (
        <div className="relative w-full h-full min-h-[380px]">
          <div ref={mapContainerRef} className="w-full h-full min-h-[380px]" />
          {mlError && (
            <div className="absolute top-14 left-3 right-3 z-20 px-3 py-1.5 rounded-lg bg-amber/25 border border-amber text-xs text-navy">
              {mlError}
            </div>
          )}
        </div>
      ) : (
        <>
          <svg className="absolute inset-0 w-full h-full" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
            <defs>
              <radialGradient id="wr-outage-heat" cx="50%" cy="50%" r="50%">
                <stop offset="0%" stopColor="#F07B2A" stopOpacity="0.42" />
                <stop offset="55%" stopColor="#3B8FD9" stopOpacity="0.16" />
                <stop offset="100%" stopColor="#3B8FD9" stopOpacity="0" />
              </radialGradient>
              <pattern id="wr-map-grid" width="10" height="10" patternUnits="userSpaceOnUse">
                <path d="M 10 0 L 0 0 0 10" fill="none" stroke="var(--color-border)" strokeWidth="0.22" opacity="0.65" />
              </pattern>
            </defs>
            <rect width="100" height="100" fill="url(#wr-map-grid)" />
            <path
              d="M 48 0 C 44 25, 58 45, 50 70 C 44 85, 52 95, 54 100"
              fill="none"
              stroke="var(--color-glacier)"
              strokeWidth="4.2"
              opacity="0.95"
            />
            {outagePoints.slice(0, 80).map((it) => {
              const { x, y } = toXY(it.household.latitude, it.household.longitude);
              return <circle key={`h-${it.household.household_id}`} cx={x} cy={y} r="9" fill="url(#wr-outage-heat)" />;
            })}
          </svg>

          {items.map((item) => {
            const { x, y } = toXY(item.household.latitude, item.household.longitude);
            const risk: RiskLevel = item.prediction?.risk_level || "unknown";
            const selected = item.household.household_id === selectedId;
            const color = riskHex(risk);
            const shouldPulse = risk === "critical" || risk === "urgent";
            return (
              <button
                key={item.household.household_id}
                type="button"
                onClick={() => onSelect(item.household.household_id)}
                title={`${item.household.display_label} (${risk})`}
                aria-label={`${item.household.display_label}, risk ${risk}`}
                className="absolute -translate-x-1/2 -translate-y-1/2 focus:outline-none z-10"
                style={{ left: `${x}%`, top: `${y}%` }}
              >
                {shouldPulse && (
                  <span
                    className="wr-pin-pulse absolute inset-0 rounded-full"
                    style={{ backgroundColor: color, width: selected ? 18 : 12, height: selected ? 18 : 12, left: -2, top: -2 }}
                  />
                )}
                <span
                  className={`block rounded-full border transition-transform ${selected ? "scale-150 ring-2 ring-navy" : "hover:scale-125"}`}
                  style={{
                    width: selected ? 13 : risk === "critical" ? 11 : risk === "urgent" ? 10 : 8,
                    height: selected ? 13 : risk === "critical" ? 11 : risk === "urgent" ? 10 : 8,
                    backgroundColor: color,
                    borderColor: "#FFFFFF",
                    boxShadow: "0 1px 4px rgba(18,38,63,0.28)",
                  }}
                />
              </button>
            );
          })}

          {responders.map((r) => {
            const { x, y } = toXY(r.latitude, r.longitude);
            return (
              <div
                key={r.responder_id}
                title={`${r.display_name} (${r.active_task_count}/${r.capacity})`}
                className="absolute -translate-x-1/2 -translate-y-1/2 z-20 pointer-events-none"
                style={{ left: `${x}%`, top: `${y}%` }}
              >
                <div className="px-1.5 py-0.5 rounded-lg bg-navy text-white text-[10px] font-mono font-semibold shadow-soft border border-white/70">
                  R{r.responder_id.replace("RESP-", "")}
                </div>
              </div>
            );
          })}
        </>
      )}

      {/* Legend */}
      <div className="absolute bottom-3 left-3 right-3 flex flex-wrap items-center justify-between gap-2 bg-surface/92 backdrop-blur border border-border rounded-xl px-3 py-1.5 text-[11px] z-20">
        <div className="flex flex-wrap items-center gap-3">
          {(["critical", "urgent", "watch", "stable", "unknown"] as RiskLevel[]).map((rk) => (
            <span key={rk} className="inline-flex items-center gap-1 font-medium text-navy">
              <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: riskHex(rk) }} />
              {rk[0].toUpperCase() + rk.slice(1)}
            </span>
          ))}
        </div>
        <span className="text-navy-muted font-mono">
          {useMapLibre ? "MapLibre GL (OpenFreeMap)" : "Offline Vector Heatmap"} · Simulated
        </span>
      </div>
    </div>
  );
}
