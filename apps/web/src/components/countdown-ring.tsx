"use client";

import React from "react";
import type { RiskLevel } from "@/lib/types";
import { fmtMinutes } from "@/lib/api";
import { riskHex } from "./risk-badge";

/** Smooth SVG countdown ring for conservative P10 time-to-danger. */
export function CountdownRing({
  minutes,
  maxMinutes = 480,
  risk,
  label = "P10 danger",
}: {
  minutes: number | null | undefined;
  maxMinutes?: number;
  risk: RiskLevel;
  label?: string;
}) {
  const size = 96;
  const stroke = 8;
  const r = (size - stroke) / 2;
  const circ = 2 * Math.PI * r;
  const ratio =
    minutes === null || minutes === undefined ? 0 : Math.max(0.03, Math.min(1, minutes / maxMinutes));
  const offset = circ * (1 - ratio);
  const color = riskHex(risk);

  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke="var(--color-glacier)"
          strokeWidth={stroke}
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={color}
          strokeWidth={stroke}
          strokeDasharray={circ}
          strokeDashoffset={minutes === null || minutes === undefined ? circ : offset}
          strokeLinecap="round"
          className="transition-all duration-500 ease-out"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
        <span className="font-mono tabular-nums text-base font-bold leading-none text-navy">
          {fmtMinutes(minutes)}
        </span>
        <span className="text-[10px] text-navy-muted mt-0.5">{label}</span>
      </div>
    </div>
  );
}
