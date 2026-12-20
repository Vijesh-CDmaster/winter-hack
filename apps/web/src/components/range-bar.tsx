"use client";

import React from "react";
import type { RiskLevel } from "@/lib/types";
import { fmtMinutes } from "@/lib/api";
import { riskHex } from "./risk-badge";

/** P10 to P90 uncertainty range bar with P50 marker (always shown instead of false precision). */
export function UncertaintyRangeBar({
  p10,
  p50,
  p90,
  risk,
  horizonMin = 720,
}: {
  p10: number | null | undefined;
  p50: number | null | undefined;
  p90: number | null | undefined;
  risk: RiskLevel;
  horizonMin?: number;
}) {
  if (p10 === null || p10 === undefined || p50 === null || p50 === undefined) {
    return (
      <div className="unknown-field rounded-lg px-2.5 py-1 text-xs font-mono">
        Range: Unknown
      </div>
    );
  }
  const hi = p90 ?? p50;
  const pct = (v: number) => Math.max(0, Math.min(100, (v / horizonMin) * 100));
  const left = pct(p10);
  const right = Math.max(left + 4, pct(hi));
  const mid = pct(p50);
  const color = riskHex(risk);

  return (
    <div className="w-full space-y-1">
      <div className="relative h-2.5 rounded-full bg-glacier/80 overflow-hidden" aria-label={`Uncertainty range ${fmtMinutes(p10)} to ${fmtMinutes(hi)}`}>
        <div
          className="absolute top-0 bottom-0 rounded-full transition-all duration-300"
          style={{ left: `${left}%`, width: `${right - left}%`, backgroundColor: color, opacity: 0.35 }}
        />
        <div
          className="absolute top-0 bottom-0 w-1.5 -ml-[3px] rounded-full transition-all duration-300"
          style={{ left: `${mid}%`, backgroundColor: color }}
        />
      </div>
      <div className="flex justify-between text-[11px] font-mono tabular-nums text-navy-muted">
        <span>P10 {fmtMinutes(p10)}</span>
        <span className="font-semibold text-navy">P50 {fmtMinutes(p50)}</span>
        <span>P90 {fmtMinutes(hi)}</span>
      </div>
    </div>
  );
}
