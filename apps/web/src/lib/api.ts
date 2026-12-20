import { getCognitoAccessToken, isCognitoAuthEnabled } from "@/lib/auth";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

async function req<T>(path: string, opts: RequestInit = {}, role = "coordinator"): Promise<T> {
  const headers = new Headers(opts.headers);
  headers.set("Content-Type", "application/json");

  if (isCognitoAuthEnabled) {
    const token = await getCognitoAccessToken();
    if (!token) throw new Error("Sign in with your WinterReady account to continue.");
    headers.set("Authorization", `Bearer ${token}`);
  } else {
    headers.set("X-Demo-Role", role);
    headers.set("X-Demo-Actor", `ui-${role}`);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...opts,
    headers,
    cache: "no-store",
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody?.error?.message || `API ${res.status}: ${path}`);
  }
  return res.json();
}

export const api = {
  summary: () => req<any>("/summary"),
  households: () => req<{ items: Array<{ household: any; prediction: any }> }>("/households"),
  householdDetail: (id: string) => req<any>(`/households/${id}`),
  registerHousehold: (payload: any) =>
    req<any>("/households", { method: "POST", body: JSON.stringify(payload) }, "resident"),
  queue: (limit = 120) => req<any>(`/scheduler/queue?limit=${limit}`),
  explain: (id: string) => req<any>(`/scheduler/explain/${id}`),
  runScheduler: (strategy = "dynamic_slack") =>
    req<any>("/scheduler/run", { method: "POST", body: JSON.stringify({ strategy }) }),
  approveTask: (task_id: string, reason = "") =>
    req<any>("/scheduler/approve", { method: "POST", body: JSON.stringify({ task_id, reason }) }),
  overrideTask: (task_id: string, reason: string, new_responder_id?: string) =>
    req<any>("/scheduler/override", {
      method: "POST",
      body: JSON.stringify({ task_id, reason, new_responder_id }),
    }),
  responders: () => req<{ items: any[] }>("/responders"),
  responderTasks: (id: string) => req<{ items: any[] }>(`/responders/${id}/tasks`, {}, "responder"),
  taskAction: (taskId: string, action: "accept" | "reject" | "arrive" | "complete" | "unable", notes = "") =>
    req<any>(`/tasks/${taskId}/${action}`, { method: "POST", body: JSON.stringify({ notes }) }, "responder"),
  submitCheckIn: (payload: any) =>
    req<any>("/check-ins", { method: "POST", body: JSON.stringify(payload) }, "resident"),
  checkIns: (reviewRequired?: boolean) =>
    req<{ items: any[] }>(
      reviewRequired !== undefined ? `/check-ins?review_required=${reviewRequired}` : "/check-ins"
    ),
  reviewCheckIn: (checkin_id: string, notes = "") =>
    req<any>("/check-ins/review", { method: "POST", body: JSON.stringify({ checkin_id, notes }) }),
  simulate: (action: string, extra: Record<string, any> = {}) =>
    req<any>("/events/simulate", { method: "POST", body: JSON.stringify({ action, ...extra }) }),
  recompute: () => req<any>("/predictions/recompute", { method: "POST" }),
  compareStrategies: () => req<any>("/simulations/latest/compare", { method: "POST" }),
  resetDemo: () => req<any>("/demo/reset", { method: "POST" }, "admin"),
  audit: () => req<{ items: any[] }>("/audit?limit=150"),
};

export function fmtMinutes(min: number | null | undefined): string {
  if (min === null || min === undefined || Number.isNaN(min)) return "Unknown";
  if (min <= 0) return "0m";
  if (min < 60) return `${Math.round(min)}m`;
  const h = Math.floor(min / 60);
  const m = Math.round(min % 60);
  return m === 0 ? `${h}h` : `${h}h ${m}m`;
}
