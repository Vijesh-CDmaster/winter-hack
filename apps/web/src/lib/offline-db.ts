/** Lightweight IndexedDB cache & offline action queue for Responder PWA. */

const DB_NAME = "winterready-offline-v1";
const DB_VERSION = 1;

export interface QueuedAction {
  id: string;
  taskId: string;
  action: "accept" | "reject" | "arrive" | "complete" | "unable";
  notes: string;
  createdAt: string;
}

function openDB(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains("tasks")) {
        db.createObjectStore("tasks", { keyPath: "task_id" });
      }
      if (!db.objectStoreNames.contains("queue")) {
        db.createObjectStore("queue", { keyPath: "id" });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

export async function cacheTasks(tasks: any[]): Promise<void> {
  if (typeof indexedDB === "undefined") return;
  const db = await openDB();
  const tx = db.transaction("tasks", "readwrite");
  const store = tx.objectStore("tasks");
  store.clear();
  for (const t of tasks) store.put(t);
}

export async function loadCachedTasks(): Promise<any[]> {
  if (typeof indexedDB === "undefined") return [];
  const db = await openDB();
  return new Promise((resolve) => {
    const tx = db.transaction("tasks", "readonly");
    const req = tx.objectStore("tasks").getAll();
    req.onsuccess = () => resolve(req.result || []);
    req.onerror = () => resolve([]);
  });
}

export async function enqueueOfflineAction(action: QueuedAction): Promise<void> {
  if (typeof indexedDB === "undefined") return;
  const db = await openDB();
  const tx = db.transaction("queue", "readwrite");
  tx.objectStore("queue").put(action);
}

export async function getOfflineQueue(): Promise<QueuedAction[]> {
  if (typeof indexedDB === "undefined") return [];
  const db = await openDB();
  return new Promise((resolve) => {
    const tx = db.transaction("queue", "readonly");
    const req = tx.objectStore("queue").getAll();
    req.onsuccess = () => resolve(req.result || []);
    req.onerror = () => resolve([]);
  });
}

export async function removeOfflineAction(id: string): Promise<void> {
  if (typeof indexedDB === "undefined") return;
  const db = await openDB();
  const tx = db.transaction("queue", "readwrite");
  tx.objectStore("queue").delete(id);
}
