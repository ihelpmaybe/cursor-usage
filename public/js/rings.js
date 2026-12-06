import { el } from "./dom.js";

const OUTER = 326.73;
const INNER = 226.08;

export function setRing(node, pct, circ = OUTER) {
  if (!node) return;
  const t = Math.min(100, Math.max(0, Number(pct) || 0)) / 100;
  node.style.strokeDasharray = String(circ);
  node.style.strokeDashoffset = String(circ * (1 - t));
}

/**
 * Outer = time left in the current *cycle* day (cuts at reset clock, e.g. 8:44 PM).
 * Inner = today’s burn vs flat 100/7 day share.
 * Pass today’s bucket { startMs, endMs } from /api/days — never calendar midnight.
 */
export function renderDayRing(pace, dayBurnPercent = null, todayBucket = null) {
  const now = Date.now();
  let startMs = todayBucket?.startMs;
  let endMs = todayBucket?.endMs;

  // Fallback: derive current cycle-day from week window if days payload missing
  if ((!startMs || !endMs) && pace?.ok && pace.start && pace.end) {
    const bucketMs = (pace.end - pace.start) / 7;
    const idx = Math.min(6, Math.max(0, Math.floor((now - pace.start) / bucketMs)));
    startMs = pace.start + idx * bucketMs;
    endMs = idx < 6 ? pace.start + (idx + 1) * bucketMs : pace.end;
  }

  const dayMs = startMs && endMs ? Math.max(1, endMs - startMs) : 86400000;
  const remainDayMs =
    endMs != null ? Math.max(0, endMs - now) : 0;
  const hoursLeftToday = remainDayMs / 3600000;
  setRing(el.ringTime, (remainDayMs / dayMs) * 100, OUTER);

  const cut = endMs
    ? new Date(endMs).toLocaleTimeString(undefined, {
        hour: "numeric",
        minute: "2-digit",
      })
    : null;

  if (hoursLeftToday >= 1) {
    el.timeLeft.textContent = hoursLeftToday.toFixed(1);
    el.timeLeftLabel.textContent = cut ? `hrs to ${cut}` : "hrs left in day";
  } else {
    el.timeLeft.textContent = String(Math.max(0, Math.round(remainDayMs / 60000)));
    el.timeLeftLabel.textContent = cut ? `min to ${cut}` : "min left in day";
  }

  // Inner = how much of today's 100/7 is still left (front-loaded week).
  const budget = todayBucket?.dayTargetPercent || pace?.evenPerDay || 100 / 7;
  const left =
    todayBucket?.dayLeftPercent != null
      ? todayBucket.dayLeftPercent
      : dayBurnPercent;
  let fill = 0;
  if (budget > 0 && left != null && !Number.isNaN(left)) {
    fill = Math.min(100, Math.max(0, (left / budget) * 100));
  }
  setRing(el.ringTodayUsed, fill, INNER);
}

export function renderRoomRing(used) {
  const room = used != null && !Number.isNaN(used) ? Math.max(0, 100 - used) : null;
  setRing(el.ringRoom, room ?? 0);
  el.roomLeft.textContent = room == null ? "—" : `${room.toFixed(0)}%`;
}
