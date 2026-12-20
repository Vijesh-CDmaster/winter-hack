"use client";

import React from "react";
import { AlertTriangle, Eye, Flame, HelpCircle, Shield } from "lucide-react";
import type { RiskLevel } from "@/lib/types";
import { t } from "@/lib/i18n";

const RISK_META: Record<
  RiskLevel,
  { bg: string; fg: string; border: string; Icon: React.ComponentType<{ className?: string }>; label: string }
> = {
  unknown: {
    bg: "bg-risk-unknown/15",
    fg: "text-risk-unknown",
    border: "border-dashed border-risk-unknown",
    Icon: HelpCircle,
    label: t.risk.unknown,
  },
  stable: {
    bg: "bg-risk-stable/12",
    fg: "text-risk-stable",
    border: "border-risk-stable/40",
    Icon: Shield,
    label: t.risk.stable,
  },
  watch: {
    bg: "bg-risk-watch/18",
    fg: "text-[#8A6700] dark:text-risk-watch",
    border: "border-risk-watch/50",
    Icon: Eye,
    label: t.risk.watch,
  },
  urgent: {
    bg: "bg-risk-urgent/15",
    fg: "text-[#A8480A] dark:text-risk-urgent",
    border: "border-risk-urgent/50",
    Icon: AlertTriangle,
    label: t.risk.urgent,
  },
  critical: {
    bg: "bg-risk-critical/14",
    fg: "text-risk-critical",
    border: "border-risk-critical/50",
    Icon: Flame,
    label: t.risk.critical,
  },
};

export function RiskBadge({ level, compact = false }: { level: RiskLevel; compact?: boolean }) {
  const meta = RISK_META[level] || RISK_META.unknown;
  const Icon = meta.Icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-semibold whitespace-nowrap ${meta.bg} ${meta.fg} ${meta.border} ${
        compact ? "px-2 py-0.5 text-xs" : "px-2.5 py-1 text-xs"
      }`}
    >
      <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>{meta.label}</span>
    </span>
  );
}

export function riskHex(level: RiskLevel): string {
  switch (level) {
    case "critical":
      return "#C2185B";
    case "urgent":
      return "#F07B2A";
    case "watch":
      return "#E6B422";
    case "stable":
      return "#3B8FD9";
    default:
      return "#8A97A8";
  }
}
