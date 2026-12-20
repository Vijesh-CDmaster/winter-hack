"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, ClipboardList, MessageSquareWarning } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { api } from "@/lib/api";
import type { AuditEvent } from "@/lib/types";

export default function AuditPage() {
  const [audit, setAudit] = useState<AuditEvent[]>([]);
  const [reviews, setReviews] = useState<any[]>([]);

  const load = async () => {
    const [a, r] = await Promise.all([api.audit(), api.checkIns(true)]);
    setAudit(a.items);
    setReviews(r.items);
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const markReviewed = async (id: string) => {
    await api.reviewCheckIn(id, "Reviewed by human coordinator.");
    await load();
  };

  return (
    <AppShell>
      <div className="max-w-5xl mx-auto px-4 py-8 space-y-6">
        <h1 className="text-2xl font-bold text-navy flex items-center gap-2">
          <ClipboardList className="w-6 h-6 text-primary" />
          Audit History & Check-In Review
        </h1>

        {reviews.length > 0 && (
          <section className="bg-surface border border-amber/60 rounded-card p-4 shadow-soft space-y-3">
            <h2 className="text-sm font-bold text-navy flex items-center gap-2">
              <MessageSquareWarning className="w-4 h-4 text-amber" />
              Messages Requiring Human Review ({reviews.length})
            </h2>
            <div className="space-y-2">
              {reviews.map((c) => (
                <div key={c.checkin_id} className="flex flex-wrap items-center justify-between gap-3 p-3 rounded-xl bg-surface-soft border border-border text-xs">
                  <div>
                    <div className="font-mono font-bold text-navy">{c.household_id} · {c.status}</div>
                    <div className="text-navy-muted mt-0.5">&ldquo;{c.message || "Structured reply"}&rdquo; — {c.parsed?.notes}</div>
                  </div>
                  <button
                    type="button"
                    onClick={() => markReviewed(c.checkin_id)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-primary text-white font-semibold min-h-[36px]"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Mark Reviewed
                  </button>
                </div>
              ))}
            </div>
          </section>
        )}

        <section className="bg-surface border border-border rounded-card overflow-hidden shadow-soft">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-surface-soft border-b border-border text-navy-muted">
                <tr>
                  <th className="p-3">Time</th>
                  <th className="p-3">Actor / Role</th>
                  <th className="p-3">Entity</th>
                  <th className="p-3">Action</th>
                  <th className="p-3">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {audit.map((ev) => (
                  <tr key={ev.audit_id} className="hover:bg-surface-soft/50">
                    <td className="p-3 font-mono tabular-nums whitespace-nowrap">{new Date(ev.timestamp).toLocaleTimeString()}</td>
                    <td className="p-3 font-mono">{ev.actor_id} <span className="text-navy-muted">({ev.actor_role})</span></td>
                    <td className="p-3 font-mono font-semibold text-primary">{ev.entity_id}</td>
                    <td className="p-3 font-mono">{ev.action}</td>
                    <td className="p-3 text-navy-muted">{ev.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </AppShell>
  );
}
