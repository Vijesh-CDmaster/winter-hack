"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Battery,
  CheckCircle2,
  ExternalLink,
  RefreshCw,
  ShieldAlert,
  Thermometer,
  UserCog,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { CoolingCurveChart } from "@/components/cooling-chart";
import { CountdownRing } from "@/components/countdown-ring";
import { UncertaintyRangeBar } from "@/components/range-bar";
import { RiskBadge } from "@/components/risk-badge";
import { RiskMap } from "@/components/risk-map";
import { api, fmtMinutes } from "@/lib/api";
import { t } from "@/lib/i18n";
import type { DashboardSummary, QueueRow, Responder, RiskLevel } from "@/lib/types";

export default function CoordinatorPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [queue, setQueue] = useState<QueueRow[]>([]);
  const [mapItems, setMapItems] = useState<any[]>([]);
  const [responders, setResponders] = useState<Responder[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<any | null>(null);
  const [filterRisk, setFilterRisk] = useState<RiskLevel | "all">("all");
  const [reassignId, setReassignId] = useState<string>("");
  const [overrideReason, setOverrideReason] = useState<string>("");
  const [toast, setToast] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadAll = useCallback(async () => {
    try {
      setError(null);
      const [sum, q, hh, resps] = await Promise.all([
        api.summary(),
        api.queue(300),
        api.households(),
        api.responders(),
      ]);
      setSummary(sum);
      setQueue(q.items);
      setMapItems(hh.items);
      setResponders(resps.items);
      setSelectedId((prev) => prev || q.items[0]?.household_id || null);
    } catch (e: any) {
      setError(e.message || "Could not reach WinterReady API at http://localhost:8000");
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (!selectedId) return;
    api
      .explain(selectedId)
      .then((data) => {
        setDetail(data);
        setReassignId(data?.task?.responder_id || "");
      })
      .catch(() => {});
  }, [selectedId]);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 4000);
  };

  const handleApprove = async () => {
    const taskId = detail?.task?.task_id;
    if (!taskId) return;
    setBusy(true);
    try {
      await api.approveTask(taskId, "Coordinator reviewed uncertainty bounds and approved visit.");
      showToast("Assignment approved by human coordinator and logged to audit trail.");
      await loadAll();
      if (selectedId) setDetail(await api.explain(selectedId));
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleOverride = async () => {
    const taskId = detail?.task?.task_id;
    if (!taskId) return;
    if (!overrideReason.trim()) {
      setError("Please enter a short reason before overriding or reassigning.");
      return;
    }
    setBusy(true);
    try {
      await api.overrideTask(taskId, overrideReason.trim(), reassignId || undefined);
      setOverrideReason("");
      showToast("Assignment overridden/reassigned with audit record.");
      await loadAll();
      if (selectedId) setDetail(await api.explain(selectedId));
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleQuickSchedule = async () => {
    setBusy(true);
    try {
      const res = await api.runScheduler("dynamic_slack");
      showToast(`Generated ${res.recommended_count} recommended tasks (${res.solver_used}). Human approval required.`);
      await loadAll();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const filteredQueue =
    filterRisk === "all" ? queue : queue.filter((r) => r.risk_level === filterRisk);
  const pred = detail?.prediction;
  const hh = detail?.household;
  const task = detail?.task;

  return (
    <AppShell
      outdoorTempC={summary?.outdoor_temp_c}
      stormActive={summary?.storm_active}
      outageCount={summary?.active_outage_feeders?.length}
      lastRecomputeAt={summary?.last_recompute_at}
    >
      <div className="max-w-[1600px] mx-auto px-4 py-4 space-y-4">
        {/* Status KPI strip */}
        {summary && (
          <div className="grid grid-cols-2 sm:grid-cols-4 xl:grid-cols-7 gap-3">
            {[
              { label: "Total homes", val: summary.total_households, tone: "text-navy" },
              { label: "Critical", val: summary.risk_counts.critical || 0, tone: "text-risk-critical" },
              { label: "Urgent", val: summary.risk_counts.urgent || 0, tone: "text-risk-urgent" },
              { label: "Watch", val: summary.risk_counts.watch || 0, tone: "text-[#8A6700] dark:text-risk-watch" },
              { label: "Unknown / Silent", val: summary.unresolved_count, tone: "text-risk-unknown" },
              { label: "Pending approval", val: summary.pending_approval_count, tone: "text-primary" },
              { label: "Completed", val: summary.completed_task_count, tone: "text-navy" },
            ].map((k) => (
              <div key={k.label} className="bg-surface border border-border rounded-card px-3.5 py-2.5 shadow-soft">
                <div className="text-[11px] font-medium text-navy-muted">{k.label}</div>
                <div className={`font-mono tabular-nums text-xl font-bold mt-0.5 ${k.tone}`}>{k.val}</div>
              </div>
            ))}
          </div>
        )}

        {toast && (
          <div className="bg-glacier border border-primary/40 text-navy rounded-xl px-4 py-2.5 text-sm font-medium flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-primary shrink-0" />
            <span>{toast}</span>
          </div>
        )}
        {error && (
          <div className="bg-risk-critical/10 border border-risk-critical/40 text-risk-critical rounded-xl px-4 py-2.5 text-sm font-medium flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* 3-pane operational layout (no falling snow on operational dashboard) */}
        <div className="grid lg:grid-cols-12 gap-4 items-stretch min-h-[640px]">
          {/* LEFT: Ranked queue */}
          <section className="lg:col-span-3 bg-surface border border-border rounded-card shadow-soft flex flex-col overflow-hidden max-h-[720px]">
            <div className="p-3.5 border-b border-border space-y-2.5">
              <div className="flex items-center justify-between">
                <h2 className="font-bold text-sm text-navy">{t.coordinator.queueTitle}</h2>
                <button
                  type="button"
                  onClick={handleQuickSchedule}
                  disabled={busy}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-glacier hover:bg-primary hover:text-white text-primary text-xs font-semibold transition-colors min-h-[32px]"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  Run Solver
                </button>
              </div>
              <div className="flex flex-wrap gap-1">
                {(["all", "critical", "urgent", "watch", "unknown", "stable"] as const).map((lvl) => (
                  <button
                    key={lvl}
                    type="button"
                    onClick={() => setFilterRisk(lvl)}
                    className={`px-2 py-0.5 rounded-full text-[11px] font-semibold capitalize border transition-colors ${
                      filterRisk === lvl
                        ? "bg-primary text-white border-primary"
                        : "bg-surface-soft text-navy-muted border-border hover:text-navy"
                    }`}
                  >
                    {lvl}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-2.5 space-y-2">
              {filteredQueue.slice(0, 60).map((row) => {
                const active = row.household_id === selectedId;
                return (
                  <button
                    key={row.household_id}
                    type="button"
                    onClick={() => setSelectedId(row.household_id)}
                    className={`wr-queue-card w-full text-left p-3 rounded-xl border space-y-2 min-h-[44px] ${
                      active
                        ? "border-primary bg-glacier/50 shadow-soft"
                        : "border-border bg-surface hover:bg-surface-soft"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-bold text-navy">{row.household_id}</span>
                      <RiskBadge level={row.risk_level} compact />
                    </div>
                    <UncertaintyRangeBar
                      p10={row.t_danger_p10_min}
                      p50={row.t_danger_p50_min}
                      p90={row.t_danger_p90_min}
                      risk={row.risk_level}
                    />
                    <p className="text-xs text-navy-muted line-clamp-2">{row.reason}</p>
                  </button>
                );
              })}
              {filteredQueue.length === 0 && (
                <div className="text-center text-sm text-navy-muted py-10">No households match this filter.</div>
              )}
            </div>
          </section>

          {/* CENTER: Map + heatmap + responder markers */}
          <section className="lg:col-span-5 flex flex-col gap-3 min-h-[440px]">
            <div className="flex-1">
              <RiskMap
                items={mapItems}
                responders={responders}
                selectedId={selectedId}
                activeOutageFeeders={summary?.active_outage_feeders || []}
                onSelect={(id) => setSelectedId(id)}
              />
            </div>
            <div className="bg-surface border border-border rounded-card px-4 py-2.5 text-xs text-navy-muted flex flex-wrap items-center justify-between gap-2">
              <span>
                Solver: <strong className="font-mono text-navy">{summary?.last_solver_used || "—"}</strong>
              </span>
              <span>{t.coordinator.unknownBanner}</span>
            </div>
          </section>

          {/* RIGHT: "Why this household?" drawer */}
          <section className="lg:col-span-4 bg-surface border border-border rounded-card shadow-soft p-4 flex flex-col gap-4 overflow-y-auto max-h-[720px]">
            <div className="flex items-start justify-between gap-2 border-b border-border pb-3">
              <div>
                <div className="text-[11px] font-semibold uppercase tracking-wide text-primary">
                  {t.coordinator.whyTitle}
                </div>
                <h2 className="text-lg font-bold text-navy mt-0.5">
                  {hh?.display_label || "Select a household"}
                </h2>
                <div className="text-xs font-mono text-navy-muted flex items-center gap-2 flex-wrap">
                  <span>{hh?.household_id} · {hh?.feeder_id} · Check-in: {hh?.last_checkin_status || "unknown"}</span>
                  {hh?.household_id && (
                    <Link
                      href={`/household?id=${encodeURIComponent(hh.household_id)}`}
                      className="inline-flex items-center gap-1 text-primary hover:underline font-semibold"
                    >
                      Full view <ExternalLink className="w-3 h-3" />
                    </Link>
                  )}
                </div>
              </div>
              {pred && <RiskBadge level={pred.risk_level} />}
            </div>

            {pred && hh ? (
              <>
                <div className="flex items-center gap-4 bg-surface-soft rounded-xl p-3 border border-border">
                  <CountdownRing
                    minutes={pred.t_danger_p10_min}
                    risk={pred.risk_level}
                    label="P10 danger"
                  />
                  <div className="flex-1 space-y-2">
                    <div className="text-xs font-medium text-navy">{pred.reason}</div>
                    <UncertaintyRangeBar
                      p10={pred.t_danger_p10_min}
                      p50={pred.t_danger_p50_min}
                      p90={pred.t_danger_p90_min}
                      risk={pred.risk_level}
                    />
                  </div>
                </div>

                {/* Thermal & Battery Clocks */}
                <CoolingCurveChart
                  curvePoints={pred.thermal.curve_points}
                  dangerTempC={pred.thermal.danger_temp_c}
                  outdoorTempC={pred.thermal.outdoor_temp_c}
                  risk={pred.risk_level}
                  status={pred.thermal.status}
                />

                <div className="grid grid-cols-2 gap-3">
                  <div className={`rounded-xl p-3 border ${pred.thermal.status === "insufficient_data" ? "unknown-field" : "border-border bg-surface-soft/60"}`}>
                    <div className="flex items-center gap-1.5 text-xs font-semibold text-navy mb-1">
                      <Thermometer className="w-4 h-4 text-primary" />
                      Thermal clock
                    </div>
                    <div className="font-mono tabular-nums text-lg font-bold text-navy">
                      {fmtMinutes(pred.thermal.time_to_threshold_min)}
                    </div>
                    <div className="text-[11px] text-navy-muted mt-1">
                      In: {hh.indoor_temp_c !== null ? `${hh.indoor_temp_c}°C` : "Unknown"} · Out: {summary?.outdoor_temp_c}°C
                    </div>
                    <div className="text-[11px] text-navy-muted">
                      τ: {hh.tau_hours !== null ? `${hh.tau_hours}h` : "Unknown"} · Limit: {hh.danger_temp_c}°C*
                    </div>
                  </div>

                  <div className={`rounded-xl p-3 border ${pred.battery.status === "unknown" ? "unknown-field" : "border-border bg-surface-soft/60"}`}>
                    <div className="flex items-center gap-1.5 text-xs font-semibold text-navy mb-1">
                      <Battery className="w-4 h-4 text-amber" />
                      Battery clock
                    </div>
                    <div className="font-mono tabular-nums text-lg font-bold text-navy">
                      {pred.battery.status === "no_device" ? "N/A" : fmtMinutes(pred.battery.runtime_min)}
                    </div>
                    <div className="text-[11px] text-navy-muted mt-1">
                      {pred.battery.device_label || "No device registered"}
                    </div>
                    <div className="text-[11px] text-navy-muted capitalize">
                      Status: {pred.battery.status.replace(/_/g, " ")}
                    </div>
                  </div>
                </div>

                {/* Slack Breakdown */}
                <div className="rounded-xl border border-border p-3 bg-surface-soft/40 space-y-1.5">
                  <div className="text-xs font-semibold text-navy">Responder arrival slack (P10)</div>
                  <div className="flex items-center justify-between font-mono tabular-nums text-xs text-navy-muted">
                    <span>Danger P10: {fmtMinutes(pred.t_danger_p10_min)}</span>
                    <span>− Travel: {fmtMinutes(pred.estimated_travel_min)}</span>
                    <span>− Service: {fmtMinutes(pred.estimated_service_min)}</span>
                  </div>
                  <div className={`font-mono tabular-nums text-base font-bold ${
                    pred.slack_p10_min !== null && pred.slack_p10_min < 0 ? "text-risk-critical" : "text-primary"
                  }`}>
                    Slack = {pred.slack_p10_min !== null ? `${Math.round(pred.slack_p10_min)} min` : "Unknown"}
                  </div>
                </div>

                {/* Human Approval Controls */}
                <div className="rounded-xl border border-primary/35 bg-glacier/30 p-3.5 space-y-3">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-navy">
                    <ShieldAlert className="w-4 h-4 text-primary" />
                    Human-Supervised Assignment
                  </div>
                  {task ? (
                    <>
                      <div className="text-xs text-navy-muted flex justify-between">
                        <span>Unit: <strong className="text-navy">{task.responder_name}</strong></span>
                        <span className="font-mono uppercase font-semibold text-primary">{task.status}</span>
                      </div>
                      <button
                        type="button"
                        disabled={busy || task.status === "approved"}
                        onClick={handleApprove}
                        className="w-full min-h-[44px] rounded-xl bg-primary hover:bg-[#2d7bc0] disabled:opacity-50 text-white font-semibold text-sm transition-colors"
                      >
                        {task.status === "approved" ? "Approved by Coordinator" : t.coordinator.approveBtn}
                      </button>

                      <div className="space-y-2 pt-1 border-t border-border">
                        <div className="flex items-center gap-1.5 text-xs font-medium text-navy">
                          <UserCog className="w-3.5 h-3.5" />
                          Override / Reassign
                        </div>
                        <select
                          value={reassignId}
                          onChange={(e) => setReassignId(e.target.value)}
                          className="w-full min-h-[40px] rounded-lg border border-border bg-surface px-2.5 text-xs text-navy"
                        >
                          {responders.map((r) => (
                            <option key={r.responder_id} value={r.responder_id}>
                              {r.display_name} ({r.active_task_count}/{r.capacity})
                            </option>
                          ))}
                        </select>
                        <input
                          type="text"
                          placeholder="Reason for override (required for audit log)"
                          value={overrideReason}
                          onChange={(e) => setOverrideReason(e.target.value)}
                          className="w-full min-h-[40px] rounded-lg border border-border bg-surface px-2.5 text-xs text-navy"
                        />
                        <button
                          type="button"
                          disabled={busy}
                          onClick={handleOverride}
                          className="w-full min-h-[40px] rounded-xl border border-amber bg-amber/20 hover:bg-amber/35 text-navy font-semibold text-xs transition-colors"
                        >
                          {t.coordinator.overrideBtn}
                        </button>
                      </div>
                    </>
                  ) : (
                    <div className="text-xs text-navy-muted">
                      No pending task assigned yet. Click <strong>Run Solver</strong> to generate recommendations.
                    </div>
                  )}
                  <p className="text-[11px] text-navy-muted">{t.coordinator.humanNote}</p>
                </div>

                {/* Assumptions */}
                <div className="space-y-1">
                  <div className="text-xs font-semibold text-navy">Assumptions & Uncertainty ({pred.model_version})</div>
                  <ul className="list-disc pl-4 space-y-1 text-[11px] text-navy-muted">
                    {pred.assumptions.map((a: string, idx: number) => (
                      <li key={idx}>{a}</li>
                    ))}
                  </ul>
                </div>
              </>
            ) : (
              <div className="text-sm text-navy-muted py-12 text-center">Select a household from the queue or map.</div>
            )}
          </section>
        </div>
      </div>
    </AppShell>
  );
}
