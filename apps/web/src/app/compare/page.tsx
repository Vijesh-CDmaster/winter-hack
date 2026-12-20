"use client";

import React, { useEffect, useState } from "react";
import { BarChart3, Play, Trophy } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { api, fmtMinutes } from "@/lib/api";
import type { StrategyMetrics } from "@/lib/types";

export default function ComparePage() {
  const [results, setResults] = useState<StrategyMetrics[]>([]);
  const [winner, setWinner] = useState<string | null>(null);
  const [seed, setSeed] = useState<number>(20261220);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runCompare = async () => {
    setBusy(true);
    setError(null);
    try {
      const sim = await api.compareStrategies();
      setResults(sim.comparison || []);
      setWinner(sim.winner_strategy || null);
      setSeed(sim.config?.seed || 20261220);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    runCompare();
  }, []);

  const maxReached = Math.max(1, ...results.map((r) => r.reached_before_danger_count));

  return (
    <AppShell>
      <div className="max-w-6xl mx-auto px-4 py-8 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <h1 className="text-2xl md:text-3xl font-bold text-navy flex items-center gap-2">
              <BarChart3 className="w-7 h-7 text-primary" />
              Strategy Comparison
            </h1>
            <p className="text-sm text-navy-muted">
              Same synthetic storm (seed <span className="font-mono">{seed}</span>) replayed across three strategies.
              All figures are computed live from simulated conditions — not real-world evidence.
            </p>
          </div>
          <button
            type="button"
            onClick={runCompare}
            disabled={busy}
            className="inline-flex items-center gap-2 min-h-[44px] px-5 rounded-xl bg-primary hover:bg-[#2d7bc0] text-white font-semibold shadow-soft disabled:opacity-60"
          >
            <Play className="w-4 h-4" />
            {busy ? "Computing..." : "Re-run Comparison"}
          </button>
        </div>

        {error && <div className="p-3 rounded-xl bg-risk-critical/10 text-risk-critical text-sm">{error}</div>}

        <div className="grid md:grid-cols-3 gap-5">
          {results.map((m) => {
            const isWinner = m.strategy === winner;
            const barPct = Math.round((m.reached_before_danger_count / maxReached) * 100);
            return (
              <div
                key={m.strategy}
                className={`rounded-[16px] p-5 border shadow-soft flex flex-col gap-4 transition-all ${
                  isWinner
                    ? "bg-surface border-primary ring-2 ring-primary/20"
                    : "bg-surface-soft/70 border-border"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-xs font-mono uppercase tracking-wide text-navy-muted">
                      {isWinner ? "Top Simulated Score" : "Baseline"}
                    </div>
                    <h2 className="text-lg font-bold text-navy mt-0.5">{m.label}</h2>
                  </div>
                  {isWinner && (
                    <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-primary text-white text-xs font-semibold">
                      <Trophy className="w-3.5 h-3.5" />
                      Best
                    </span>
                  )}
                </div>

                <div className="space-y-1.5">
                  <div className="text-xs text-navy-muted">Reached before modeled P10 danger</div>
                  <div className={`font-mono tabular-nums text-4xl font-bold ${isWinner ? "text-primary" : "text-navy"}`}>
                    {m.reached_before_danger_count}
                    <span className="text-base font-normal text-navy-muted"> / {m.households_requiring_action}</span>
                  </div>
                  <div className="h-3 rounded-full bg-glacier overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all duration-700 ${isWinner ? "bg-primary" : "bg-risk-unknown"}`}
                      style={{ width: `${barPct}%` }}
                    />
                  </div>
                </div>

                <dl className="grid grid-cols-2 gap-3 text-xs pt-2 border-t border-border">
                  <div>
                    <dt className="text-navy-muted">Negative slack</dt>
                    <dd className="font-mono tabular-nums font-bold text-base text-risk-critical">{m.negative_slack_count}</dd>
                  </div>
                  <div>
                    <dt className="text-navy-muted">Unserved</dt>
                    <dd className="font-mono tabular-nums font-bold text-base text-navy">{m.unserved_count}</dd>
                  </div>
                  <div>
                    <dt className="text-navy-muted">Avg response</dt>
                    <dd className="font-mono tabular-nums font-bold text-navy">{fmtMinutes(m.avg_response_min)}</dd>
                  </div>
                  <div>
                    <dt className="text-navy-muted">P90 response</dt>
                    <dd className="font-mono tabular-nums font-bold text-navy">{fmtMinutes(m.p90_response_min)}</dd>
                  </div>
                  <div>
                    <dt className="text-navy-muted">Avg travel</dt>
                    <dd className="font-mono tabular-nums font-bold text-navy">{fmtMinutes(m.avg_travel_min)}</dd>
                  </div>
                  <div>
                    <dt className="text-navy-muted">Utilization</dt>
                    <dd className="font-mono tabular-nums font-bold text-navy">{m.responder_utilization_pct}%</dd>
                  </div>
                </dl>

                <div className="text-[11px] font-mono text-navy-muted pt-2 border-t border-border">
                  Engine: {m.solver_used} · SIMULATED
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </AppShell>
  );
}
