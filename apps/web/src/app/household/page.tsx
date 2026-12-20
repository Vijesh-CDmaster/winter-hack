"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Battery, CheckCircle2, ClipboardList, ShieldCheck, Thermometer } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { CoolingCurveChart } from "@/components/cooling-chart";
import { CountdownRing } from "@/components/countdown-ring";
import { UncertaintyRangeBar } from "@/components/range-bar";
import { RiskBadge } from "@/components/risk-badge";
import { api, fmtMinutes } from "@/lib/api";

export default function HouseholdDetailPage() {
  const [hhId, setHhId] = useState("");
  const [data, setData] = useState<any | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setHhId(new URLSearchParams(window.location.search).get("id")?.trim() || "");
  }, []);

  useEffect(() => {
    if (!hhId) return;
    api
      .householdDetail(hhId)
      .then(setData)
      .catch((e: any) => setError(e.message));
  }, [hhId]);

  const hh = data?.household;
  const pred = data?.prediction;
  const checkins: any[] = data?.checkins || [];
  const tasks: any[] = data?.tasks || [];

  return (
    <AppShell>
      <div className="max-w-5xl mx-auto px-4 py-8 space-y-6">
        <div className="flex items-center justify-between gap-4">
          <Link
            href="/coordinator"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-surface border border-border text-sm font-medium text-navy hover:bg-surface-soft"
          >
            <ArrowLeft className="w-4 h-4" />
            Back to Dashboard
          </Link>
          {pred && <RiskBadge level={pred.risk_level} />}
        </div>

        {error && <div className="p-3 rounded-xl bg-risk-critical/10 text-risk-critical text-sm">{error}</div>}

        {hh && pred ? (
          <div className="space-y-6">
            <section className="bg-surface border border-border rounded-[18px] shadow-soft p-6 grid md:grid-cols-3 gap-6 items-center">
              <div className="md:col-span-2 space-y-2">
                <div className="font-mono text-xs text-primary font-semibold">{hh.household_id} · SYNTHETIC RECORD</div>
                <h1 className="text-2xl md:text-3xl font-bold text-navy">{hh.display_label}</h1>
                <p className="text-sm text-navy-muted">{pred.reason}</p>
                <div className="pt-2">
                  <UncertaintyRangeBar
                    p10={pred.t_danger_p10_min}
                    p50={pred.t_danger_p50_min}
                    p90={pred.t_danger_p90_min}
                    risk={pred.risk_level}
                  />
                </div>
              </div>
              <div className="flex justify-center">
                <CountdownRing minutes={pred.t_danger_p10_min} risk={pred.risk_level} label="P10 danger" />
              </div>
            </section>

            <section className="grid md:grid-cols-2 gap-5">
              <div className="bg-surface border border-border rounded-card p-5 shadow-soft space-y-3">
                <h2 className="font-bold text-navy flex items-center gap-2">
                  <Thermometer className="w-4 h-4 text-primary" />
                  Thermal Forecast & Assumptions
                </h2>
                <CoolingCurveChart
                  curvePoints={pred.thermal.curve_points}
                  dangerTempC={pred.thermal.danger_temp_c}
                  outdoorTempC={pred.thermal.outdoor_temp_c}
                  risk={pred.risk_level}
                  status={pred.thermal.status}
                />
                <dl className="grid grid-cols-2 gap-2 text-xs">
                  <div className="bg-surface-soft rounded-lg p-2.5 border border-border">
                    <dt className="text-navy-muted">Building archetype</dt>
                    <dd className="font-mono font-semibold text-navy capitalize">{hh.building_type.replace(/_/g, " ")}</dd>
                  </div>
                  <div className={hh.tau_hours === null ? "unknown-field rounded-lg p-2.5" : "bg-surface-soft rounded-lg p-2.5 border border-border"}>
                    <dt className="text-navy-muted">Thermal constant τ</dt>
                    <dd className="font-mono font-semibold">{hh.tau_hours !== null ? `${hh.tau_hours} h` : "Unknown"}</dd>
                  </div>
                  <div className={hh.indoor_temp_c === null ? "unknown-field rounded-lg p-2.5" : "bg-surface-soft rounded-lg p-2.5 border border-border"}>
                    <dt className="text-navy-muted">Indoor temp</dt>
                    <dd className="font-mono font-semibold">{hh.indoor_temp_c !== null ? `${hh.indoor_temp_c} °C` : "Unknown"}</dd>
                  </div>
                  <div className="bg-surface-soft rounded-lg p-2.5 border border-border">
                    <dt className="text-navy-muted">Feeder / Power</dt>
                    <dd className="font-mono font-semibold">{hh.feeder_id} · {hh.power_available === true ? "ON" : hh.power_available === false ? "OUT" : "Unknown"}</dd>
                  </div>
                </dl>
              </div>

              <div className="bg-surface border border-border rounded-card p-5 shadow-soft space-y-4">
                <h2 className="font-bold text-navy flex items-center gap-2">
                  <Battery className="w-4 h-4 text-amber" />
                  Device Battery & Consent
                </h2>
                <div className={pred.battery.status === "unknown" ? "unknown-field rounded-xl p-3 text-xs" : "bg-surface-soft rounded-xl p-3 border border-border text-xs space-y-1"}>
                  <div className="font-semibold text-navy">{pred.battery.device_label || "No registered essential device"}</div>
                  <div className="font-mono text-base font-bold text-navy">
                    {pred.battery.status === "no_device" ? "N/A" : fmtMinutes(pred.battery.runtime_min)}
                  </div>
                  <div className="text-navy-muted capitalize">Status: {pred.battery.status.replace(/_/g, " ")}</div>
                  {pred.battery.missing_fields?.length > 0 && (
                    <div className="text-risk-unknown">Missing: {pred.battery.missing_fields.join(", ")}</div>
                  )}
                </div>

                <div className="rounded-xl border border-border bg-surface-soft p-3 text-xs space-y-1">
                  <div className="font-semibold text-navy flex items-center gap-1.5">
                    <ShieldCheck className="w-4 h-4 text-primary" />
                    Consent Record
                  </div>
                  {hh.consent ? (
                    <>
                      <div>Location shared: <strong>{hh.consent.share_location ? "Yes" : "No"}</strong></div>
                      <div>Device needs shared: <strong>{hh.consent.share_device_needs ? "Yes" : "No"}</strong></div>
                      <div>Check-ins shared: <strong>{hh.consent.share_checkins ? "Yes" : "No"}</strong></div>
                    </>
                  ) : (
                    <div className="unknown-field rounded px-2 py-1">No active consent record</div>
                  )}
                </div>

                <ul className="list-disc pl-4 space-y-1 text-[11px] text-navy-muted">
                  {pred.assumptions.map((a: string, i: number) => <li key={i}>{a}</li>)}
                </ul>
              </div>
            </section>

            <section className="grid md:grid-cols-2 gap-5">
              <div className="bg-surface border border-border rounded-card p-5 shadow-soft space-y-3">
                <h2 className="font-bold text-navy flex items-center gap-2 text-sm">
                  <CheckCircle2 className="w-4 h-4 text-primary" />
                  Check-In History ({checkins.length})
                </h2>
                {checkins.length === 0 ? (
                  <p className="text-xs text-navy-muted unknown-field rounded-lg p-3">No check-ins recorded — silence is never treated as safety.</p>
                ) : (
                  <ul className="space-y-2 text-xs">
                    {checkins.map((c) => (
                      <li key={c.checkin_id} className="p-2.5 rounded-lg bg-surface-soft border border-border">
                        <div className="font-mono font-bold text-navy">{c.status} · {new Date(c.submitted_at).toLocaleString()}</div>
                        {c.message && <div className="text-navy-muted mt-0.5">&ldquo;{c.message}&rdquo;</div>}
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="bg-surface border border-border rounded-card p-5 shadow-soft space-y-3">
                <h2 className="font-bold text-navy flex items-center gap-2 text-sm">
                  <ClipboardList className="w-4 h-4 text-primary" />
                  Assignment History ({tasks.length})
                </h2>
                {tasks.length === 0 ? (
                  <p className="text-xs text-navy-muted">No assignments generated for this household yet.</p>
                ) : (
                  <ul className="space-y-2 text-xs">
                    {tasks.map((tk) => (
                      <li key={tk.task_id} className="p-2.5 rounded-lg bg-surface-soft border border-border">
                        <div className="flex justify-between font-mono font-bold text-navy">
                          <span>{tk.task_id} → {tk.responder_name}</span>
                          <span className="uppercase text-primary">{tk.status}</span>
                        </div>
                        <div className="text-navy-muted mt-0.5">Slack: {tk.slack_p10_min ?? "Unknown"}m · {tk.outcome_notes || tk.reason}</div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </section>
          </div>
        ) : (
          !error && <div className="text-sm text-navy-muted py-12 text-center">Loading household record...</div>
        )}
      </div>
    </AppShell>
  );
}
