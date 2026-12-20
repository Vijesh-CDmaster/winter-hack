"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  AlertCircle,
  BarChart3,
  ClipboardList,
  CircleUserRound,
  Home,
  Moon,
  PanelLeft,
  Radio,
  ShieldCheck,
  Snowflake,
  Sparkles,
  Sun,
  UserCheck,
} from "lucide-react";
import { t } from "@/lib/i18n";
import {
  AnimatedSidebar,
  AnimatedSidebarClose,
  AnimatedSidebarContent,
  AnimatedSidebarFooter,
  AnimatedSidebarGroup,
  AnimatedSidebarGroupContent,
  AnimatedSidebarGroupLabel,
  AnimatedSidebarHeader,
  AnimatedSidebarInset,
  AnimatedSidebarMenu,
  AnimatedSidebarMenuButton,
  AnimatedSidebarMenuItem,
  AnimatedSidebarOverlay,
  AnimatedSidebarProvider,
  AnimatedSidebarRail,
  AnimatedSidebarTrigger,
  useAnimatedSidebar,
} from "@/components/motion/animated-sidebar";

const GENERAL_NAV = [
  { href: "/", label: "Overview", Icon: Home },
  { href: "/coordinator", label: "Coordinator Dashboard", Icon: Activity },
  { href: "/resident", label: "Residents", Icon: CircleUserRound },
  { href: "/responder", label: "Responders", Icon: Radio },
];

const OPERATIONS_NAV = [
  { href: "/simulation", label: "Storm Simulation", Icon: Sparkles },
  { href: "/compare", label: "Strategy Compare", Icon: BarChart3 },
  { href: "/unresolved", label: "Unresolved Alerts", Icon: AlertCircle },
  { href: "/audit", label: "Audit Log", Icon: ClipboardList },
];

function AppNavigation({
  pathname,
  dark,
  reducedMotion,
  toggleDark,
  toggleMotion,
  outdoorTempC,
  stormActive,
  outageCount,
  lastRecomputeAt,
  children,
}: {
  pathname: string;
  dark: boolean;
  reducedMotion: boolean;
  toggleDark: () => void;
  toggleMotion: () => void;
  outdoorTempC?: number | null;
  stormActive?: boolean;
  outageCount?: number;
  lastRecomputeAt?: string | null;
  children: React.ReactNode;
}) {
  const router = useRouter();
  const { setMobileOpen } = useAnimatedSidebar();
  const navigate = (href: string) => {
    setMobileOpen(false);
    router.push(href);
  };
  const renderItems = (items: typeof GENERAL_NAV) =>
    items.map(({ href, label, Icon }) => {
      const active = href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
      return (
        <AnimatedSidebarMenuItem key={href}>
          <AnimatedSidebarMenuButton
            isActive={active}
            icon={<Icon className="size-4" />}
            onSelect={() => navigate(href)}
          >
            {label}
          </AnimatedSidebarMenuButton>
        </AnimatedSidebarMenuItem>
      );
    });

  return (
    <>
      <AnimatedSidebarOverlay />
      <AnimatedSidebar
        ariaLabel="WinterReady primary navigation"
        collapsible="icon"
        className="min-h-0"
        panelClassName="flex h-full flex-col border-r border-border"
      >
        <AnimatedSidebarHeader className="h-16 shrink-0 px-3">
          <Link href="/" onClick={() => setMobileOpen(false)} className="flex min-h-11 w-full items-center gap-3 overflow-hidden px-1">
            <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-primary text-white shadow-soft">
              <Snowflake className="size-4.5" />
            </span>
            <span className="truncate text-base font-bold text-navy group-data-[state=collapsed]/sidebar:hidden">
              WinterReady
            </span>
          </Link>
          <AnimatedSidebarClose className="ml-auto shrink-0 text-navy-muted hover:bg-surface-soft md:hidden">
            <span aria-hidden="true">×</span>
          </AnimatedSidebarClose>
        </AnimatedSidebarHeader>

        <AnimatedSidebarContent className="min-h-0 px-2 py-2">
          <AnimatedSidebarGroup>
            <AnimatedSidebarGroupLabel>General</AnimatedSidebarGroupLabel>
            <AnimatedSidebarGroupContent>
              <AnimatedSidebarMenu>{renderItems(GENERAL_NAV)}</AnimatedSidebarMenu>
            </AnimatedSidebarGroupContent>
          </AnimatedSidebarGroup>
          <AnimatedSidebarGroup className="mt-4">
            <AnimatedSidebarGroupLabel>Winter operations</AnimatedSidebarGroupLabel>
            <AnimatedSidebarGroupContent>
              <AnimatedSidebarMenu>{renderItems(OPERATIONS_NAV)}</AnimatedSidebarMenu>
            </AnimatedSidebarGroupContent>
          </AnimatedSidebarGroup>
        </AnimatedSidebarContent>

        <AnimatedSidebarFooter className="h-16 shrink-0 px-3">
          <div className="flex w-full items-center gap-3 rounded-xl px-1 py-2">
            <span className="grid size-9 shrink-0 place-items-center rounded-full bg-amber text-xs font-bold text-navy">WR</span>
            <span className="min-w-0 flex-1 group-data-[state=collapsed]/sidebar:hidden">
              <span className="block truncate text-sm font-semibold text-navy">WinterReady</span>
              <span className="block truncate text-xs text-navy-muted">Simulation workspace</span>
            </span>
          </div>
        </AnimatedSidebarFooter>
        <AnimatedSidebarRail />
      </AnimatedSidebar>

      <AnimatedSidebarInset className="min-w-0 bg-bg">
        <div className="flex h-7 shrink-0 items-center justify-center gap-2 border-b border-border bg-glacier px-3 text-center text-[11px] font-medium text-navy">
          <ShieldCheck className="size-3.5 shrink-0 text-primary" />
          <span className="truncate">{t.simulationBanner}</span>
        </div>
        <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center justify-between gap-3 border-b border-border bg-surface/95 px-4 backdrop-blur">
          <div className="flex min-w-0 items-center gap-2">
            <AnimatedSidebarTrigger className="shrink-0 text-navy-muted hover:bg-surface-soft hover:text-navy">
              <PanelLeft className="size-4" />
            </AnimatedSidebarTrigger>
          </div>
          <div className="flex items-center gap-2">
            {outdoorTempC !== undefined && outdoorTempC !== null && (
              <span className="hidden items-center gap-1.5 rounded-full border border-border bg-surface-soft px-2.5 py-1 text-xs tabular-nums sm:inline-flex">
                <span className={`size-2 rounded-full ${stormActive ? "bg-risk-urgent" : "bg-primary"}`} />
                {outdoorTempC.toFixed(1)}°C
                {outageCount ? ` · ${outageCount} outage${outageCount > 1 ? "s" : ""}` : ""}
              </span>
            )}
            {lastRecomputeAt && (
              <span className="hidden rounded-full border border-border bg-surface-soft px-2.5 py-1 text-[11px] tabular-nums text-navy-muted xl:inline-flex">
                Updated {new Date(lastRecomputeAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
              </span>
            )}
            <button type="button" onClick={toggleMotion} className="min-h-9 rounded-xl border border-border bg-surface px-2.5 text-xs font-medium text-navy-muted hover:bg-surface-soft">
              {reducedMotion ? "Motion Off" : "Motion On"}
            </button>
            <button type="button" onClick={toggleDark} aria-label={dark ? "Switch to light mode" : "Switch to dark mode"} className="flex size-9 items-center justify-center rounded-xl border border-border bg-surface text-navy hover:bg-surface-soft">
              {dark ? <Sun className="size-4 text-amber" /> : <Moon className="size-4" />}
            </button>
          </div>
        </header>
        <main className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden relative">{children}</main>
      </AnimatedSidebarInset>
    </>
  );
}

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
    <AnimatedSidebarProvider className="h-dvh min-h-0 w-full overflow-hidden bg-bg text-navy">
      <AppNavigation
        pathname={pathname}
        dark={dark}
        reducedMotion={reducedMotion}
        toggleDark={toggleDark}
        toggleMotion={toggleMotion}
        outdoorTempC={outdoorTempC}
        stormActive={stormActive}
        outageCount={outageCount}
        lastRecomputeAt={lastRecomputeAt}
      >
        {children}
      </AppNavigation>
    </AnimatedSidebarProvider>
  );
}
