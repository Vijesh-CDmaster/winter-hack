"use client";

import React from "react";
import type { RiskLevel } from "@/lib/types";
import { riskHex } from "./risk-badge";

/**
 * Clean icy-blue SVG plot of the Hearthline Newtonian passive cooling curve
 * T(t) = T_out + (T_0 - T_out) * e^(-t/tau) with dashed placeholder danger threshold.
 */
export function CoolingCurveChart({
  curvePoints,
  dangerTempC,
  outdoorTempC,
  risk,
  status,
}: {
  curvePoints: Array<{ hours: number; temp_c: number }>;
  dangerTempC: number;
  outdoorTempC: number | null;
  risk: RiskLevel;
  status: string;
}) {
  if (!curvePoints || curvePoints.length < 2) {
    return (
      <div className="unknown-field rounded-xl px-3 py-4 text-xs text-center font-mono">
        Cooling curve unavailable — {status.replace(/_/g, " ")} (insufficient inputs)
      </div>
    );
  }

  const width = 320;
  const height = 140;
  const padL = 34;
  const padR = 12;
  const padT = 12;
  const padB = 24;

  const maxH = Math.max(1, ...curvePoints.map((p) => p.hours));
  const temps = [...curvePoints.map((p) => p.temp_c), dangerTempC];
  if (outdoorTempC !== null) temps.push(outdoorTempC);
  const minT = Math.floor(Math.min(...temps) - 2);
  const maxT = Math.ceil(Math.max(...temps) + 2);
  const spanT = Math.max(1, maxT - minT);

  const sx = (h: number) => padL + (h / maxH) * (width - padL - padR);
  const sy = (temp: number) => padT + (1 - (temp - minT) / spanT) * (height - padT - padB);

  const linePath = curvePoints
    .map((p, i) => `${i === 0 ? "M" : "L"} ${sx(p.hours).toFixed(1)} ${sy(p.temp_c).toFixed(1)}`)
    .join(" ");

  const areaPath = `${linePath} L ${sx(curvePoints[curvePoints.length - 1].hours).toFixed(1)} ${(
    height - padB
  ).toFixed(1)} L ${sx(curvePoints[0].hours).toFixed(1)} ${(height - padB).toFixed(1)} Z`;

  const dangerY = sy(dangerTempC);
  const color = riskHex(risk);

  return (
    <div className="rounded-xl border border-border bg-surface p-2.5 space-y-1">
      <div className="flex items-center justify-between text-[11px]">
        <span className="font-semibold text-navy">Indoor Cooling Forecast (°C)</span>
        <span className="font-mono text-navy-muted">0h → {Math.round(maxH)}h</span>
      </div>
      <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-auto" role="img" aria-label="Indoor temperature cooling forecast curve">
        {/* Horizontal gridlines */}
        {[minT, (minT + maxT) / 2, maxT].map((val, idx) => (
          <g key={idx}>
            <line
              x1={padL}
              y1={sy(val)}
              x2={width - padR}
              y2={sy(val)}
              stroke="var(--color-border)"
              strokeWidth="0.8"
            />
            <text
              x={padL - 4}
              y={sy(val) + 3}
              textAnchor="end"
              fontSize="9"
              fill="var(--color-text-muted)"
              fontFamily="var(--font-mono)"
            >
              {Math.round(val)}°
            </text>
          </g>
        ))}

        {/* Placeholder danger threshold line */}
        <line
          x1={padL}
          y1={dangerY}
          x2={width - padR}
          y2={dangerY}
          stroke="#C2185B"
          strokeWidth="1.2"
          strokeDasharray="4 3"
        />
        <text
          x={width - padR - 2}
          y={Math.max(padT + 9, dangerY - 4)}
          textAnchor="end"
          fontSize="8.5"
          fill="#C2185B"
          fontFamily="var(--font-mono)"
        >
          Limit {dangerTempC.toFixed(0)}°C*
        </text>

        {/* Soft gradient fill under curve */}
        <path d={areaPath} fill={color} opacity="0.12" />
        {/* Cooling curve line */}
        <path d={linePath} fill="none" stroke={color} strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />

        {/* Current point marker */}
        <circle cx={sx(curvePoints[0].hours)} cy={sy(curvePoints[0].temp_c)} r="3.5" fill={color} stroke="#FFFFFF" strokeWidth="1.5" />

        {/* X-axis ticks */}
        {[0, maxH / 2, maxH].map((h, i) => (
          <text
            key={i}
            x={sx(h)}
            y={height - 6}
            textAnchor={i === 0 ? "start" : i === 2 ? "end" : "middle"}
            fontSize="9"
            fill="var(--color-text-muted)"
            fontFamily="var(--font-mono)"
          >
            +{Math.round(h)}h
          </text>
        ))}
      </svg>
    </div>
  );
}
