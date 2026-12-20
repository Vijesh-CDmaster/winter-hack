"use client";

import React, {
  createContext,
  useContext,
  useState,
  type ButtonHTMLAttributes,
  type HTMLAttributes,
  type ReactNode,
} from "react";
import { PanelLeftClose, PanelLeftOpen } from "lucide-react";

type SidebarContextValue = {
  state: "expanded" | "collapsed";
  setState: (state: "expanded" | "collapsed") => void;
  mobileOpen: boolean;
  setMobileOpen: (open: boolean) => void;
};

const SidebarContext = createContext<SidebarContextValue | null>(null);

function useSidebar() {
  const context = useContext(SidebarContext);
  if (!context) throw new Error("Animated sidebar components require a provider.");
  return context;
}

export function useAnimatedSidebar() {
  return useSidebar();
}

export function AnimatedSidebarProvider({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  const [state, setState] = useState<"expanded" | "collapsed">("expanded");
  const [mobileOpen, setMobileOpen] = useState(false);
  return (
    <SidebarContext.Provider value={{ state, setState, mobileOpen, setMobileOpen }}>
      <div
        className={`group/sidebar flex w-full ${className}`}
        data-state={state}
        style={{ "--sidebar-width": "16.25rem", "--sidebar-width-icon": "4.25rem" } as React.CSSProperties}
      >
        {children}
      </div>
    </SidebarContext.Provider>
  );
}

export function AnimatedSidebar({
  children,
  ariaLabel,
  className = "",
  panelClassName = "",
  collapsible,
}: {
  children: ReactNode;
  ariaLabel: string;
  className?: string;
  panelClassName?: string;
  collapsible?: "icon";
}) {
  const { state, mobileOpen } = useSidebar();
  return (
    <aside
      aria-label={ariaLabel}
      className={`relative z-40 shrink-0 transition-[width,transform] duration-300 ${className} ${
        state === "collapsed" ? "w-[var(--sidebar-width-icon)]" : "w-[var(--sidebar-width)]"
      } max-md:fixed max-md:left-0 max-md:top-0 max-md:h-screen ${
        mobileOpen ? "max-md:translate-x-0" : "max-md:-translate-x-full"
      }`}
    >
      <div className={`h-full bg-[var(--color-surface)] transition-[width] duration-300 ${panelClassName}`}>
        {children}
      </div>
    </aside>
  );
}

export function AnimatedSidebarHeader({ children, className = "" }: HTMLAttributes<HTMLDivElement>) {
  return <div className={`flex min-h-14 items-center ${className}`}>{children}</div>;
}

export function AnimatedSidebarContent({ children, className = "" }: HTMLAttributes<HTMLDivElement>) {
  return <div className={`flex-1 overflow-y-auto ${className}`}>{children}</div>;
}

export function AnimatedSidebarFooter({ children, className = "" }: HTMLAttributes<HTMLDivElement>) {
  return <div className={`flex items-center border-t ${className}`}>{children}</div>;
}

export function AnimatedSidebarGroup({ children, className = "" }: HTMLAttributes<HTMLDivElement>) {
  return <div className={className}>{children}</div>;
}

export function AnimatedSidebarGroupContent({ children, className = "" }: HTMLAttributes<HTMLDivElement>) {
  return <div className={className}>{children}</div>;
}

export function AnimatedSidebarGroupLabel({ children, className = "" }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={`px-3 pb-1 pt-2 text-[10px] font-semibold uppercase tracking-[0.16em] text-navy-muted group-data-[state=collapsed]/sidebar:hidden ${className}`}>
      {children}
    </div>
  );
}

export function AnimatedSidebarMenu({ children, className = "", hoverPillClassName = "", hoverPillContainerClassName = "" }: HTMLAttributes<HTMLDivElement> & { hoverPillClassName?: string; hoverPillContainerClassName?: string }) {
  return <div className={`space-y-1 ${className}`} data-hover-pill={hoverPillClassName} data-hover-container={hoverPillContainerClassName}>{children}</div>;
}

export function AnimatedSidebarMenuItem({ children }: HTMLAttributes<HTMLDivElement>) {
  return <div className="relative">{children}</div>;
}

export function AnimatedSidebarMenuButton({
  children,
  icon,
  badge,
  isActive,
  ariaExpanded,
  onSelect,
  className = "",
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  icon: ReactNode;
  badge?: string;
  isActive?: boolean;
  ariaExpanded?: boolean;
  onSelect?: () => void;
}) {
  const { state } = useSidebar();
  return (
    <button
      type="button"
      aria-expanded={ariaExpanded}
      title={state === "collapsed" ? String(children) : undefined}
      onClick={onSelect}
      className={`relative flex min-h-10 w-full items-center gap-3 overflow-hidden rounded-xl px-3 text-left text-sm transition-colors outline-none focus-visible:ring-2 focus-visible:ring-primary ${
        isActive ? "bg-glacier text-primary font-semibold" : "text-navy-muted hover:bg-surface-soft hover:text-navy"
      } ${className}`}
    >
      <span className="shrink-0">{icon}</span>
      <span className="truncate group-data-[state=collapsed]/sidebar:hidden">{children}</span>
      {badge ? (
        <span className="ml-auto rounded-full bg-primary px-1.5 py-0.5 text-[10px] text-white group-data-[state=collapsed]/sidebar:hidden">
          {badge}
        </span>
      ) : null}
    </button>
  );
}

export function AnimatedSidebarMenuSub({ children, open }: { children: ReactNode; open: boolean }) {
  return (
    <div className={`ml-7 border-l border-border pl-2 overflow-hidden transition-[max-height,opacity] duration-200 group-data-[state=collapsed]/sidebar:hidden ${open ? "max-h-40 opacity-100" : "max-h-0 opacity-0"}`}>
      {open ? children : null}
    </div>
  );
}

export function AnimatedSidebarMenuSubItem({ children }: HTMLAttributes<HTMLDivElement>) {
  return <div>{children}</div>;
}

export function AnimatedSidebarMenuSubButton({
  children,
  isActive,
  onSelect,
}: {
  children: ReactNode;
  isActive?: boolean;
  onSelect?: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onSelect}
      className={`block w-full rounded-lg px-2 py-1.5 text-left text-xs transition-colors ${isActive ? "bg-surface-soft font-semibold text-primary" : "text-navy-muted hover:bg-surface-soft hover:text-navy"}`}
    >
      {children}
    </button>
  );
}

export function AnimatedSidebarClose({ children, className = "" }: ButtonHTMLAttributes<HTMLButtonElement>) {
  const { setMobileOpen } = useSidebar();
  return (
    <button type="button" onClick={() => setMobileOpen(false)} className={`grid size-8 place-items-center rounded-lg ${className}`}>
      {children}
    </button>
  );
}

export function AnimatedSidebarTrigger({ children, className = "" }: ButtonHTMLAttributes<HTMLButtonElement>) {
  const { state, setState, mobileOpen, setMobileOpen } = useSidebar();
  const toggle = () => {
    if (typeof window !== "undefined" && window.matchMedia("(max-width: 767px)").matches) {
      setMobileOpen(!mobileOpen);
    } else {
      setState(state === "collapsed" ? "expanded" : "collapsed");
    }
  };
  return (
    <button
      type="button"
      aria-label={state === "collapsed" ? "Expand sidebar" : "Collapse sidebar"}
      onClick={toggle}
      className={`grid size-9 place-items-center rounded-lg ${className}`}
    >
      {children ?? (state === "collapsed" ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />)}
    </button>
  );
}

export function AnimatedSidebarOverlay() {
  const { mobileOpen, setMobileOpen } = useSidebar();
  if (!mobileOpen) return null;
  return (
    <button
      type="button"
      aria-label="Close navigation"
      onClick={() => setMobileOpen(false)}
      className="fixed inset-0 z-30 bg-navy/30 backdrop-blur-[1px] md:hidden"
    />
  );
}

export function AnimatedSidebarRail() {
  const { state, setState } = useSidebar();
  return (
    <button
      type="button"
      aria-label={state === "collapsed" ? "Expand sidebar" : "Collapse sidebar"}
      onClick={() => setState(state === "collapsed" ? "expanded" : "collapsed")}
      className="absolute right-0 top-1/2 hidden h-16 w-2 -translate-y-1/2 translate-x-1/2 rounded-full border border-border bg-surface shadow-soft transition-colors hover:bg-glacier md:block"
    />
  );
}

export function AnimatedSidebarInset({ children, className = "" }: HTMLAttributes<HTMLDivElement>) {
  return <div className={`flex min-w-0 flex-1 flex-col ${className}`}>{children}</div>;
}
