import { el, setStatus } from "./dom.js";
import { usage, setUsage } from "./state.js";
import { saveLocal } from "./storage.js";
import { computePace } from "./pace.js";
import { fmtPct, nowMs, parseLocalInput, toLocalInputValue } from "./format.js";
import { renderMetrics } from "./render.js";

export function applyManualFieldsFromUsage() {
  if (usage.usedPercent != null) {
    el.manualUsed.value = String(Number(usage.usedPercent.toFixed(2)));
  }
  if (usage.cycleEndMs) el.manualReset.value = toLocalInputValue(usage.cycleEndMs);
  const p = computePace();
  if (p.ok) el.manualDaysLeft.value = String(p.daysLeft.toFixed(2));
}

export function readManualIntoUsage() {
  const used = Number(el.manualUsed.value);
  if (Number.isFinite(used)) usage.usedPercent = used;
  const end = parseLocalInput(el.manualReset.value);
  if (end) {
    usage.cycleEndMs = end;
    const weekDays = Math.max(1, Number(el.weekDays.value) || 7);
    if (!usage.cycleStartMs) usage.cycleStartMs = end - weekDays * 86400000;
  } else {
    const daysLeft = Number(el.manualDaysLeft.value);
    if (Number.isFinite(daysLeft) && daysLeft >= 0) {
      usage.cycleEndMs = nowMs() + daysLeft * 86400000;
      const weekDays = Math.max(1, Number(el.weekDays.value) || 7);
      usage.cycleStartMs = usage.cycleEndMs - weekDays * 86400000;
    }
  }
  usage.source = "manual";
  saveLocal();
}

export async function syncFromCursor() {
  setStatus("Syncing…");
  el.btnSync.disabled = true;
  try {
    const res = await fetch("/api/usage", { cache: "no-store" });
    const data = await res.json();
    if (!data.ok) {
      setStatus(
        `Sync failed: ${data.error || "unknown"}. Enter % + reset manually.`,
        "err"
      );
      return;
    }
    setUsage({
      usedPercent: data.usedPercent,
      cycleStartMs: data.cycleStartMs,
      cycleEndMs: data.cycleEndMs,
      source: data.source || "cursor-api",
      planName: data.planName,
      autoPercent: data.autoPercent,
      apiPercent: data.apiPercent,
      fetchedAt: data.fetchedAt,
    });
    applyManualFieldsFromUsage();
    saveLocal();
    await renderMetrics();
    const when = usage.cycleEndMs
      ? new Date(usage.cycleEndMs).toLocaleString()
      : "unknown";
    setStatus(`Synced ${fmtPct(usage.usedPercent)} · resets ${when}`, "ok");
  } catch (err) {
    setStatus(`Sync error: ${err?.message || err}`, "err");
  } finally {
    el.btnSync.disabled = false;
  }
}
