"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, CloudOff, MapPin, Navigation, RefreshCw, XCircle } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { ResponderLanternIllustration } from "@/components/illustrations";
import { RiskBadge } from "@/components/risk-badge";
import { api, fmtMinutes } from "@/lib/api";
import { t } from "@/lib/i18n";
import {
  cacheTasks,
  enqueueOfflineAction,
  getOfflineQueue,
  loadCachedTasks,
  removeOfflineAction,
} from "@/lib/offline-db";
import type { Responder, TaskAssignment } from "@/lib/types";

export default function ResponderPage() {
  const [responders, setResponders] = useState<Responder[]>([]);
  const [selectedResp, setSelectedResp] = useState("RESP-01");
  const [tasks, setTasks] = useState<TaskAssignment[]>([]);
  const [syncState, setSyncState] = useState<"synced" | "queued" | "offline">("synced");
  const [queuedCount, setQueuedCount] = useState(0);
  const [note, setNote] = useState("");
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    if (typeof window !== "undefined" && "serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
    api.responders().then((r) => {
      setResponders(r.items);
      if (r.items[0]?.responder_id) setSelectedResp(r.items[0].responder_id);
    }).catch(() => {});
  }, []);

  const syncQueue = useCallback(async () => {
    const q = await getOfflineQueue();
    setQueuedCount(q.length);
    if (!q.length) {
      setSyncState(navigator.onLine ? "synced" : "offline");
      return;
    }
    if (!navigator.onLine) {
      setSyncState("offline");
      return;
    }
    for (const item of q) {
      try {
        await api.taskAction(item.taskId, item.action, item.notes);
        await removeOfflineAction(item.id);
      } catch {
        setSyncState("queued");
        return;
      }
    }
    setQueuedCount(0);
    setSyncState("synced");
  }, []);

  const loadTasks = useCallback(async () => {
    try {
      const res = await api.responderTasks(selectedResp);
      setTasks(res.items);
      await cacheTasks(res.items);
      await syncQueue();
    } catch {
      const cached = await loadCachedTasks();
      setTasks(cached);
      setSyncState("offline");
    }
  }, [selectedResp, syncQueue]);

  useEffect(() => {
    loadTasks();
    const onOnline = () => syncQueue().then(loadTasks);
    const onOffline = () => setSyncState("offline");
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, [loadTasks, syncQueue]);

  const activeTask = tasks.find((item) =>
    ["approved", "accepted", "en_route", "arrived"].includes(item.status)
  );

  const handleAction = async (action: "arrive" | "complete" | "unable") => {
    if (!activeTask) return;
    if (!navigator.onLine) {
      await enqueueOfflineAction({
        id: `${activeTask.task_id}-${Date.now()}`,
        taskId: activeTask.task_id,
        action,
        notes: note,
        createdAt: new Date().toISOString(),
      });
      setQueuedCount((c) => c + 1);
      setSyncState("queued");
      setToast("Saved offline — will sync automatically when online.");
      return;
    }
    try {
      await api.taskAction(activeTask.task_id, action, note || `Marked ${action} via Responder PWA`);
      setNote("");
      setToast(`Recorded: ${action.toUpperCase()}`);
      await loadTasks();
    } catch {
      await enqueueOfflineAction({
        id: `${activeTask.task_id}-${Date.now()}`,
        taskId: activeTask.task_id,
        action,
        notes: note,
        createdAt: new Date().toISOString(),
      });
      setQueuedCount((c) => c + 1);
      setSyncState("queued");
      setToast("Connection issue — queued in IndexedDB.");
    }
  };

  return (
    <AppShell>
      <div className="max-w-md mx-auto px-4 py-6 pb-28 space-y-5">
        <div className="flex items-center justify-between gap-2">
          <select
            value={selectedResp}
            onChange={(e) => setSelectedResp(e.target.value)}
            className="min-h-[40px] rounded-xl border border-border bg-surface px-3 text-sm font-semibold text-navy"
          >
            {responders.map((r) => (
              <option key={r.responder_id} value={r.responder_id}>
                {r.display_name}
              </option>
            ))}
          </select>

          <span
            className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold border ${
              syncState === "synced"
                ? "bg-primary/12 text-primary border-primary/40"
                : syncState === "queued"
                ? "bg-amber/20 text-navy border-amber"
                : "bg-risk-unknown/15 text-risk-unknown border-dashed border-risk-unknown"
            }`}
          >
            {syncState === "offline" ? <CloudOff className="w-3.5 h-3.5" /> : <RefreshCw className="w-3.5 h-3.5" />}
            {t.responder.sync[syncState]}
            {queuedCount > 0 ? ` (${queuedCount})` : ""}
          </span>
        </div>

        {toast && (
          <div className="bg-glacier border border-primary/40 rounded-xl px-4 py-2 text-xs font-semibold text-navy">
            {toast}
          </div>
        )}

        {activeTask ? (
          <div className="bg-surface border border-border rounded-[20px] shadow-card p-5 space-y-4">
            <div className="flex items-center justify-between">
              <span className="font-mono text-xs font-bold text-navy-muted">{activeTask.task_id}</span>
              <RiskBadge level={activeTask.risk_level} />
            </div>

            <div>
              <h1 className="text-2xl font-bold text-navy">{activeTask.household_label}</h1>
              <p className="text-sm text-navy-muted mt-1">{activeTask.reason}</p>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs bg-surface-soft rounded-xl p-3 border border-border">
              <div>
                <div className="text-navy-muted">P10 danger</div>
                <div className="font-mono tabular-nums font-bold text-base text-navy">{fmtMinutes(activeTask.t_danger_p10_min)}</div>
              </div>
              <div>
                <div className="text-navy-muted">Travel est.</div>
                <div className="font-mono tabular-nums font-bold text-base text-navy">{fmtMinutes(activeTask.estimated_travel_min)}</div>
              </div>
              <div className="col-span-2 pt-1 border-t border-border">
                Status: <strong className="font-mono uppercase text-primary">{activeTask.status}</strong>
              </div>
            </div>

            {activeTask.latitude && activeTask.longitude ? (
              <a
                href={`https://www.openstreetmap.org/?mlat=${activeTask.latitude}&mlon=${activeTask.longitude}#map=15/${activeTask.latitude}/${activeTask.longitude}`}
                target="_blank"
                rel="noreferrer"
                className="w-full min-h-[48px] rounded-xl bg-glacier hover:bg-primary hover:text-white text-primary font-bold flex items-center justify-center gap-2 transition-colors"
              >
                <Navigation className="w-4 h-4" />
                {t.responder.directions} (OpenStreetMap)
              </a>
            ) : (
              <div className="unknown-field rounded-xl px-3 py-2 text-xs">
                Location hidden — active resident consent required.
              </div>
            )}

            <textarea
              rows={2}
              placeholder="Optional outcome notes (cached offline if disconnected)"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              className="w-full rounded-xl border border-border bg-surface-soft p-3 text-sm text-navy"
            />
          </div>
        ) : (
          <div className="bg-surface border border-border rounded-[20px] p-8 text-center space-y-3 shadow-soft">
            <ResponderLanternIllustration className="w-40 h-32 mx-auto" />
            <div className="font-bold text-navy">No active assigned tasks</div>
            <p className="text-xs text-navy-muted">Approved assignments appear here and cache offline automatically.</p>
          </div>
        )}

        {/* Thumb-reachable bottom action bar */}
        <div className="fixed bottom-0 left-0 right-0 z-30 bg-surface/95 backdrop-blur border-t border-border p-3">
          <div className="max-w-md mx-auto grid grid-cols-3 gap-2.5">
            <button
              type="button"
              disabled={!activeTask}
              onClick={() => handleAction("arrive")}
              className="min-h-[54px] rounded-xl bg-glacier text-primary font-bold text-sm flex flex-col items-center justify-center gap-0.5 disabled:opacity-40"
            >
              <MapPin className="w-4 h-4" />
              {t.responder.arrived}
            </button>
            <button
              type="button"
              disabled={!activeTask}
              onClick={() => handleAction("complete")}
              className="min-h-[54px] rounded-xl bg-primary text-white font-bold text-sm flex flex-col items-center justify-center gap-0.5 shadow-soft disabled:opacity-40"
            >
              <CheckCircle2 className="w-4 h-4" />
              {t.responder.assisted}
            </button>
            <button
              type="button"
              disabled={!activeTask}
              onClick={() => handleAction("unable")}
              className="min-h-[54px] rounded-xl bg-risk-urgent/18 border border-risk-urgent/50 text-navy font-bold text-sm flex flex-col items-center justify-center gap-0.5 disabled:opacity-40"
            >
              <XCircle className="w-4 h-4 text-risk-urgent" />
              {t.responder.unable}
            </button>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
