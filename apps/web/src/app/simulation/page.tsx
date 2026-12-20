"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { CloudSnow, FastForward, Play, RefreshCw, RotateCcw, Zap } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { api } from "@/lib/api";
import { isCognitoAuthEnabled } from "@/lib/auth";
import type { DashboardSummary } from "@/lib/types";

export default function SimulationPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [busy, setBusy] = useState(false);
  const [log, setLog] = useState<string[]>([]);

  const pushLog = (msg: string) => setLog((prev) => [`[${new Date().toLocaleTimeString()}] ${msg}`, ...prev].slice(0, 12));

  const load = async () => {
    setSummary(await api.summary());
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const act = async (label: string, fn: () => Promise<any>) => {
    setBusy(true);
    try {
      await fn();
      await load();
      pushLog(`OK — ${label}`);
    } catch (e: any) {
      pushLog(`ERROR — ${label}: ${e.message}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AppShell
      outdoorTempC={summary?.outdoor_temp_c}
      stormActive={summary?.storm_active}
      outageCount={summary?.active_outage_feeders?.length}
      lastRecomputeAt={summary?.last_recompute_at}
    >
      <div className="max-w-5xl mx-auto px-4 py-8 space-y-6">
        <div className="space-y-1">
          <h1 className="text-2xl md:text-3xl font-bold text-navy">Simulation Control Panel</h1>
          <p className="text-sm text-navy-muted">
            Deterministic Northpine Demo District (seed <span className="font-mono">20261220</span>). Drive the 9-step judge demo without manual database edits.
          </p>
        </div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          <button
            type="button"
            disabled={busy}
            onClick={() => act("Start Winter Storm (-12°C)", () => api.simulate("start_storm", { outdoor_temp_c: -12 }))}
            className="min-h-[64px] bg-surface border border-border hover:border-primary rounded-card p-4 shadow-soft flex items-center gap-3 text-left"
          >
            <CloudSnow className="w-6 h-6 text-primary shrink-0" />
            <div>
              <div className="font-bold text-sm text-navy">Start Storm</div>
              <div className="text-xs text-navy-muted">Drop outdoor temp to −12 °C</div>
            </div>
          </button>

          <button
            type="button"
            disabled={busy}
            onClick={() => act("Trigger Outage (west, river)", () => api.simulate("trigger_outage", { feeder_ids: ["feeder-west", "feeder-river"] }))}
            className="min-h-[64px] bg-surface border border-border hover:border-risk-urgent rounded-card p-4 shadow-soft flex items-center gap-3 text-left"
          >
            <Zap className="w-6 h-6 text-risk-urgent shrink-0" />
            <div>
              <div className="font-bold text-sm text-navy">Trigger Outage</div>
              <div className="text-xs text-navy-muted">West & River feeders go offline</div>
            </div>
          </button>

          <button
            type="button"
            disabled={busy}
            onClick={() => act("Advance Storm +60m", () => api.simulate("advance", { minutes: 60 }))}
            className="min-h-[64px] bg-surface border border-border hover:border-primary rounded-card p-4 shadow-soft flex items-center gap-3 text-left"
          >
            <FastForward className="w-6 h-6 text-primary shrink-0" />
            <div>
              <div className="font-bold text-sm text-navy">Advance +60 min</div>
              <div className="text-xs text-navy-muted">Step cooling & outdoor temp</div>
            </div>
          </button>

          <button
            type="button"
            disabled={busy}
            onClick={() => act("Recompute Monte Carlo", () => api.recompute())}
            className="min-h-[64px] bg-surface border border-border hover:border-primary rounded-card p-4 shadow-soft flex items-center gap-3 text-left"
          >
            <RefreshCw className="w-6 h-6 text-primary shrink-0" />
            <div>
              <div className="font-bold text-sm text-navy">Recalculate Risk</div>
              <div className="text-xs text-navy-muted">Update P10/P50/P90 clocks</div>
            </div>
          </button>

          <button
            type="button"
            disabled={busy}
            onClick={() => act("Run OR-Tools Scheduler", () => api.runScheduler("dynamic_slack"))}
            className="min-h-[64px] bg-amber/20 border border-amber hover:bg-amber/30 rounded-card p-4 shadow-soft flex items-center gap-3 text-left"
          >
            <Play className="w-6 h-6 text-navy shrink-0" />
            <div>
              <div className="font-bold text-sm text-navy">Run Slack Scheduler</div>
              <div className="text-xs text-navy-muted">Queue for human approval</div>
            </div>
          </button>

          {!isCognitoAuthEnabled && (
            <button
              type="button"
              disabled={busy}
              onClick={() => act("Reset Deterministic Scenario", () => api.resetDemo())}
              className="min-h-[64px] bg-surface border border-risk-critical/40 hover:bg-risk-critical/10 rounded-card p-4 shadow-soft flex items-center gap-3 text-left"
            >
              <RotateCcw className="w-6 h-6 text-risk-critical shrink-0" />
              <div>
                <div className="font-bold text-sm text-navy">Reset Scenario</div>
                <div className="text-xs text-navy-muted">Restore 300-home baseline</div>
              </div>
            </button>
          )}
        </div>

        <div className="flex flex-wrap gap-3">
          <Link href="/coordinator" className="px-4 py-2.5 rounded-xl bg-primary text-white text-sm font-semibold">View Dashboard</Link>
          <Link href="/compare" className="px-4 py-2.5 rounded-xl bg-glacier text-primary text-sm font-semibold">Compare 3 Strategies</Link>
          <Link href="/audit" className="px-4 py-2.5 rounded-xl border border-border bg-surface text-navy text-sm font-semibold">Audit Log</Link>
        </div>

        <div className="bg-surface border border-border rounded-card p-4 shadow-soft space-y-2">
          <div className="text-xs font-semibold uppercase tracking-wide text-navy-muted">Simulation Activity Log</div>
          {log.length === 0 ? (
            <div className="text-xs text-navy-muted">Click any control above to step through the storm demo.</div>
          ) : (
            <ul className="font-mono text-xs space-y-1 text-navy">
              {log.map((l, i) => <li key={i}>{l}</li>)}
            </ul>
          )}
        </div>
      </div>
    </AppShell>
  );
}
