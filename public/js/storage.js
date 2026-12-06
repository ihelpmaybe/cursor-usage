import { el } from "./dom.js";
import { burn, usage, tasks, setUsage, setTasks, patchBurn } from "./state.js";

export const LS_KEY = "cursor-usage-desk-v1";

export function loadLocal() {
  try {
    const raw = localStorage.getItem(LS_KEY);
    if (!raw) return;
    const data = JSON.parse(raw);
    if (data.usage) {
      const next = { ...usage, ...data.usage };
      // Never restore account identifiers into the desk face.
      delete next.email;
      setUsage(next);
    }
    if (typeof data.burnHours === "number") el.burnHours.value = String(data.burnHours);
    if (typeof data.soakRate === "number" && el.soakRate) {
      el.soakRate.value = String(data.soakRate);
    }
    if (typeof data.weekDays === "number") el.weekDays.value = String(data.weekDays);
    if (typeof data.stopAt === "number" && el.burnStopAt) {
      el.burnStopAt.value = String(data.stopAt);
    }
    if (data.burn && typeof data.burn === "object") {
      patchBurn({
        armed: Boolean(data.burn.armed),
        forceNow: Boolean(data.burn.forceNow),
        stopAt: Number(data.burn.stopAt) || 99.5,
        scriptLaunched: Boolean(data.burn.scriptLaunched),
        active: false,
      });
      if (el.burnStopAt) el.burnStopAt.value = String(burn.stopAt);
    }
  } catch {
    /* ignore */
  }
}

export function saveLocal() {
  localStorage.setItem(
    LS_KEY,
    JSON.stringify({
      usage: {
        usedPercent: usage.usedPercent,
        cycleStartMs: usage.cycleStartMs,
        cycleEndMs: usage.cycleEndMs,
        source: usage.source,
        planName: usage.planName,
        fetchedAt: usage.fetchedAt,
      },
      burnHours: Number(el.burnHours.value) || 4,
      soakRate: Number(el.soakRate?.value) || 8,
      weekDays: Number(el.weekDays.value) || 7,
      stopAt: Number(el.burnStopAt?.value) || burn.stopAt || 99.5,
      burn: {
        armed: burn.armed,
        forceNow: burn.forceNow,
        stopAt: burn.stopAt,
        scriptLaunched: burn.scriptLaunched,
      },
      savedAt: new Date().toISOString(),
    })
  );
}

export async function loadTasks() {
  try {
    const res = await fetch("/api/tasks");
    const data = await res.json();
    if (Array.isArray(data.tasks) && data.tasks.length) {
      setTasks(data.tasks);
      return;
    }
  } catch {
    /* fall through */
  }
  const cached = localStorage.getItem(`${LS_KEY}:tasks`);
  if (cached) {
    try {
      setTasks(JSON.parse(cached));
      return;
    } catch {
      /* ignore */
    }
  }
  setTasks([]);
}

export async function persistTasks() {
  localStorage.setItem(`${LS_KEY}:tasks`, JSON.stringify(tasks));
  try {
    await fetch("/api/tasks", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tasks }),
    });
  } catch {
    /* offline ok */
  }
}
