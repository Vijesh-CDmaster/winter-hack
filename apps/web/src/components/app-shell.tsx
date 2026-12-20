"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  AlertCircle,
  BarChart3,
  ClipboardList,
  Home,
  Moon,
  Radio,
  ShieldCheck,
  Snowflake,
  Sparkles,
  Sun,
  UserCheck,
} from "lucide-react";
import { t } from "@/lib/i18n";

const NAV_ITEMS = [
  { href: "/", label: t.nav.home, Icon: Home },
  { href: "/coordinator", label: t.nav.coordinator, Icon: Activity },
  { href: "/compare", label: t.nav.compare, Icon: BarChart3 },
  { href: "/unresolved", label: t.nav.unresolved, Icon: AlertCircle },
  { href: "/resident", label: t.nav.resident, Icon: UserCheck },
  { href: "/responder", label: t.nav.responder, Icon: Radio },
  { href: "/simulation", label: t.nav.simulation, Icon: Sparkles },
  { href: "/audit", label: t.nav.audit, Icon: ClipboardList },
];

export function AppShell({
  children,
  outdoorTempC,
  stormActive,
  outageCount,
  lastRecomputeAt,
}: {
  children: React.ReactNode;
  outdoorTempC?: number | null;
  stormActive?: boolean;
  outageCount?: number;
  lastRecomputeAt?: string | null;
}) {
  const pathname = usePathname();
  const [dark, setDark] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(false);

  useEffect(() => {
    const savedTheme = localStorage.getItem("wr-theme");
    const prefersDark = window.matchMedia?.("(prefers-color-scheme: dark)").matches;
    const isDark = savedTheme ? savedTheme === "dark" : false && prefersDark; // light mode by default per spec
    setDark(savedTheme ? savedTheme === "dark" : false);
    document.documentElement.classList.toggle("dark", savedTheme ? savedTheme === "dark" : false && prefersDark);
    void isDark;

    const savedMotion = localStorage.getItem("wr-reduced-motion");
    const rm = savedMotion === "true";
    setReducedMotion(rm);
    document.documentElement.classList.toggle("reduced-motion", rm);
  }, []);

  const toggleDark = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    localStorage.setItem("wr-theme", next ? "dark" : "light");
  };

  const toggleMotion = () => {
    const next = !reducedMotion;
    setReducedMotion(next);
    document.documentElement.classList.toggle("reduced-motion", next);
    localStorage.setItem("wr-reduced-motion", String(next));
  };

  return (
    <div className="min-h-screen flex flex-col bg-bg text-navy">
      {/* Persistent SIMULATION safety banner */}
      <div className="bg-glacier border-b border-border px-4 py-1.5 text-center text-xs font-medium text-navy flex items-center justify-center gap-2 z-30">
        <ShieldCheck className="w-3.5 h-3.5 text-primary shrink-0" />
        <span>{t.simulationBanner}</span>
      </div>

      {/* Main top navigation bar */}
      <header className="sticky top-0 z-20 bg-surface/95 backdrop-blur border-b border-border px-4 h-14 flex items-center justify-between gap-4">
        <div className="flex items-center gap-5 min-w-0">
          <Link href="/" className="flex items-center gap-2 font-bold text-lg text-navy shrink-0">
            <span className="w-8 h-8 rounded-xl bg-primary text-white flex items-center justify-center shadow-soft">
              <Snowflake className="w-4.5 h-4.5" />
            </span>
            <span>{t.brand}</span>
          </Link>

          <nav className="hidden lg:flex items-center gap-1" aria-label="Primary navigation">
            {NAV_ITEMS.map(({ href, label, Icon }) => {
              const active = pathname === href;
              return (
                <Link
                  key={href}
                  href={href}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-sm font-medium transition-colors min-h-[36px] ${
                    active
                      ? "bg-glacier text-primary font-semibold"
                      : "text-navy-muted hover:bg-surface-soft hover:text-navy"
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  <span>{label}</span>
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {outdoorTempC !== undefined && outdoorTempC !== null && (
            <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-surface-soft border border-border text-xs font-mono tabular-nums">
              <span className={`w-2 h-2 rounded-full ${stormActive ? "bg-risk-urgent" : "bg-primary"}`} />
              {outdoorTempC.toFixed(1)}°C
              {outageCount ? ` · ${outageCount} outage${outageCount > 1 ? "s" : ""}` : ""}
            </span>
          )}
          {lastRecomputeAt && (
            <span className="hidden xl:inline-flex items-center px-2.5 py-1 rounded-full bg-surface-soft text-[11px] font-mono tabular-nums text-navy-muted border border-border">
              Updated {new Date(lastRecomputeAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
            </span>
          )}
          <button
            type="button"
            onClick={toggleMotion}
            className="min-h-[36px] px-2.5 rounded-xl border border-border bg-surface hover:bg-surface-soft text-xs font-medium text-navy-muted"
            title="Toggle animations / reduced motion"
          >
            {reducedMotion ? "Motion Off" : "Motion On"}
          </button>
          <button
            type="button"
            onClick={toggleDark}
            aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
            className="min-h-[36px] min-w-[36px] flex items-center justify-center rounded-xl border border-border bg-surface hover:bg-surface-soft text-navy"
          >
            {dark ? <Sun className="w-4 h-4 text-amber" /> : <Moon className="w-4 h-4" />}
          </button>
        </div>
      </header>

      {/* Mobile horizontal nav */}
      <nav className="lg:hidden flex items-center gap-1 overflow-x-auto px-3 py-2 bg-surface border-b border-border">
        {NAV_ITEMS.map(({ href, label, Icon }) => {
          const active = pathname === href;
          return (
            <Link
              key={href}
              href={href}
              className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium whitespace-nowrap min-h-[40px] ${
                active ? "bg-glacier text-primary font-semibold" : "text-navy-muted bg-surface-soft/50"
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{label}</span>
            </Link>
          );
        })}
      </nav>

      <main className="flex-1 relative z-10">{children}</main>
    </div>
  );
}
