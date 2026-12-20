"use client";

import React from "react";
import Link from "next/link";
import {
  Activity,
  BarChart3,
  Radio,
  ShieldCheck,
  Sparkles,
  UserCheck,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { CheckInPhoneIllustration, ResponderLanternIllustration } from "@/components/illustrations";
import { AmbientSnowfall } from "@/components/snowfall";
export default function LandingPage() {
  return (
    <AppShell>
      {/* Gentle ambient snow — landing screen only */}
      <AmbientSnowfall />

      <div className="relative z-10 mx-auto w-full max-w-[1500px] px-4 py-8 md:px-8 md:py-10 space-y-8">
        <section className="grid items-center gap-8 rounded-[20px] border border-border bg-surface p-6 shadow-card md:grid-cols-2 md:p-10">
          <div>
            <p className="inline-flex items-center gap-2 rounded-full bg-glacier px-3 py-1 text-xs font-semibold text-primary">
              <ShieldCheck className="size-3.5" />
              Human-approved winter care
            </p>
            <h1 className="mt-5 max-w-xl text-3xl font-bold leading-tight tracking-tight text-navy md:text-5xl">
              Turn winter warnings into timely care.
            </h1>
            <p className="mt-4 max-w-2xl text-base leading-7 text-navy-muted">
              WinterReady models indoor cooling, battery endurance, and responder capacity with transparent uncertainty—helping coordinators act before danger thresholds are reached.
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link href="/coordinator" className="inline-flex min-h-12 items-center gap-2 rounded-xl bg-primary px-5 font-semibold text-white shadow-soft hover:bg-[#2d7bc0]">
                <Activity className="size-4" /> Coordinator dashboard
              </Link>
              <Link href="/simulation" className="inline-flex min-h-12 items-center gap-2 rounded-xl bg-amber px-5 font-semibold text-navy shadow-soft hover:opacity-95">
                <Sparkles className="size-4" /> Run storm demo
              </Link>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3 border-l-0 border-border md:border-l md:pl-8">
            {[["Hearthline", "Predict risk"], ["Relay", "Coordinate care"], ["Human approval", "Required"]].map(([title, detail]) => (
              <div key={title} className="rounded-xl border border-border bg-surface-soft p-3">
                <p className="text-[10px] uppercase tracking-[0.14em] text-navy-muted">{title}</p>
                <p className="mt-2 text-sm font-semibold text-navy">{detail}</p>
              </div>
            ))}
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
