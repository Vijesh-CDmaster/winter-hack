"use client";

import React from "react";
import Link from "next/link";
import { Activity, ArrowRight, BarChart3, Radio, ShieldCheck, Sparkles, UserCheck } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import {
  CheckInPhoneIllustration,
  HouseInSnowIllustration,
  ResponderLanternIllustration,
} from "@/components/illustrations";
import { AmbientSnowfall } from "@/components/snowfall";

export default function LandingPage() {
  return (
    <AppShell>
      {/* Gentle ambient snow — landing screen only */}
      <AmbientSnowfall />

      <div className="relative z-10 max-w-6xl mx-auto px-4 py-12 md:py-16 space-y-12">
        <section className="bg-surface border border-border rounded-[20px] shadow-card p-8 md:p-12 grid md:grid-cols-2 gap-8 items-center">
          <div className="space-y-5">
            <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-glacier text-primary text-xs font-semibold">
              <ShieldCheck className="w-3.5 h-3.5" />
              Hearthline + Relay · Simulation Prototype
            </span>
            <h1 className="text-3xl md:text-5xl font-bold tracking-tight text-navy leading-tight">
              Turn winter warnings into timely, human-approved care.
            </h1>
            <p className="text-base md:text-lg text-navy-muted leading-relaxed">
              WinterReady models indoor cooling and essential device battery endurance with transparent uncertainty ranges,
              then helps coordinators review and approve responder visits before a danger threshold is reached.
            </p>
            <div className="flex flex-wrap gap-3 pt-2">
              <Link
                href="/coordinator"
                className="inline-flex items-center gap-2 min-h-[48px] px-6 rounded-xl bg-primary hover:bg-[#2d7bc0] text-white font-semibold shadow-soft transition-colors"
              >
                <Activity className="w-4.5 h-4.5" />
                Open Coordinator Dashboard
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                href="/simulation"
                className="inline-flex items-center gap-2 min-h-[48px] px-5 rounded-xl bg-amber hover:opacity-95 text-navy font-semibold shadow-soft transition-opacity"
              >
                <Sparkles className="w-4.5 h-4.5" />
                Run 9-Step Storm Demo
              </Link>
            </div>
          </div>
          <div className="flex items-center justify-center bg-surface-soft rounded-[18px] p-6 border border-border">
            <HouseInSnowIllustration className="w-full max-w-[300px] h-auto" />
          </div>
        </section>

        <section className="grid md:grid-cols-3 gap-6">
          <Link
            href="/resident"
            className="group bg-surface border border-border hover:border-primary rounded-[16px] p-6 shadow-soft flex flex-col gap-4 transition-all"
          >
            <div className="bg-surface-soft rounded-xl p-4 flex justify-center">
              <CheckInPhoneIllustration className="w-36 h-28" />
            </div>
            <div className="space-y-1.5">
              <div className="flex items-center gap-2 font-bold text-navy text-lg">
                <UserCheck className="w-5 h-5 text-primary" />
                Resident Check-In
              </div>
              <p className="text-sm text-navy-muted">
                Plain-language registration, consent control, large-text mode, and one-tap safety updates.
              </p>
            </div>
          </Link>

          <Link
            href="/responder"
            className="group bg-surface border border-border hover:border-primary rounded-[16px] p-6 shadow-soft flex flex-col gap-4 transition-all"
          >
            <div className="bg-surface-soft rounded-xl p-4 flex justify-center">
              <ResponderLanternIllustration className="w-36 h-28" />
            </div>
            <div className="space-y-1.5">
              <div className="flex items-center gap-2 font-bold text-navy text-lg">
                <Radio className="w-5 h-5 text-amber" />
                Responder PWA
              </div>
              <p className="text-sm text-navy-muted">
                Mobile task card with offline IndexedDB cache, sync status chip, and thumb-reachable outcome steps.
              </p>
            </div>
          </Link>

          <Link
            href="/compare"
            className="group bg-surface border border-border hover:border-primary rounded-[16px] p-6 shadow-soft flex flex-col gap-4 transition-all"
          >
            <div className="bg-surface-soft rounded-xl p-4 flex flex-col justify-center items-center h-[144px] gap-2">
              <BarChart3 className="w-12 h-12 text-primary" />
              <span className="font-mono text-xs text-navy-muted tabular-nums">FCFS vs Static vs Dynamic Slack</span>
            </div>
            <div className="space-y-1.5">
              <div className="flex items-center gap-2 font-bold text-navy text-lg">
                <BarChart3 className="w-5 h-5 text-primary" />
                Strategy Comparison
              </div>
              <p className="text-sm text-navy-muted">
                Replay the identical synthetic storm across three dispatch strategies with live computed metrics.
              </p>
            </div>
          </Link>
        </section>
      </div>
    </AppShell>
  );
}
