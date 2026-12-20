"use client";

import React, { useEffect, useState } from "react";
import { AlertCircle, HelpCircle } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { RiskBadge } from "@/components/risk-badge";
import { api } from "@/lib/api";
import type { QueueRow } from "@/lib/types";

export default function UnresolvedPage() {
  const [rows, setRows] = useState<QueueRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .queue(300)
      .then((q) => {
        const unresolved = (q.items as QueueRow[]).filter(
          (r) => r.last_checkin_status === "unknown" || r.risk_level === "unknown" || r.unknown_fields.length > 0
        );
        setRows(unresolved);
      })
      .catch((e: any) => setError(e.message));
  }, []);

  return (
    <AppShell>
      <div className="max-w-5xl mx-auto px-4 py-8 space-y-6">
        <div className="bg-surface border border-dashed border-risk-unknown rounded-[16px] p-5 flex items-start gap-3 shadow-soft">
          <AlertCircle className="w-6 h-6 text-risk-unknown shrink-0 mt-0.5" />
          <div className="space-y-1">
            <h1 className="text-2xl font-bold text-navy">Unresolved & Unknown Cases ({rows.length})</h1>
            <p className="text-sm text-navy-muted">
              <strong>Silence is never treated as safety.</strong> Households without a recent check-in or with missing
              indoor temperature / battery specifications remain visible here for partner-approved human follow-up.
            </p>
          </div>
        </div>

        {error && <div className="p-3 rounded-xl bg-risk-critical/10 text-risk-critical text-sm">{error}</div>}

        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {rows.slice(0, 60).map((r) => (
            <div key={r.household_id} className="bg-surface border border-dashed border-risk-unknown rounded-card p-4 space-y-2 shadow-soft">
              <div className="flex items-center justify-between">
                <span className="font-mono text-sm font-bold text-navy">{r.household_id}</span>
                <RiskBadge level={r.risk_level} compact />
              </div>
              <div className="text-xs text-navy-muted">{r.display_label} · {r.feeder_id}</div>
              <div className="unknown-field rounded-lg px-2.5 py-1.5 text-xs flex items-center gap-1.5">
                <HelpCircle className="w-3.5 h-3.5 shrink-0" />
                <span>
                  {r.unknown_fields.length > 0
                    ? `Missing: ${r.unknown_fields.join(", ")}`
                    : "No check-in received yet"}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
