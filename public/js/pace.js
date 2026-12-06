import { el } from "./dom.js";
import { burn, usage } from "./state.js";
import { nowMs, parseLocalInput } from "./format.js";

/**
 * Window resolution:
 * - Prefer synced cycleStart/End ms.
 * - Manual datetime-local overrides end (parsed as local wall time).
 * - Days-left invents an end from now; start back-fills from true cycle length.
 */
export function resolveWindow(now = nowMs()) {
  const formWeekDays = Math.max(1, Number(el.weekDays.value) || 7);
  let end = usage.cycleEndMs;
  let start = usage.cycleStartMs;

  const manualEnd = parseLocalInput(el.manualReset.value);
  if (manualEnd) end = manualEnd;

  if (!end) {
    const daysLeft = Number(el.manualDaysLeft.value);
    if (Number.isFinite(daysLeft) && daysLeft >= 0) {
      end = now + daysLeft * 86400000;
    }
  }

  if (!start && end) {
    start = end - formWeekDays * 86400000;
  }

  if (start && end && end <= start) {
    end = start + formWeekDays * 86400000;
  }

  return { start, end, formWeekDays, now };
}

/**
 * Pace model (Cursor weekly = linear through billingCycleStart→End):
 *
 * expected      = elapsed / cycle * 100
 * delta         = used - expected   (+ over, − under)
 * remain        = 100 - used
 * neededPerDay  = remain / daysLeft
 *
 * Identity when under: neededPerDay ≈ evenPerDay + catchUp/daysLeft
 * so todayTarget must NOT add catchUp again on top of neededPerDay.
 *
 * Cruise today target = neededPerDay (finish the week evenly from here).
 * Burn window target  = remain (soak everything left).
 */
export function computePace() {
  const used =
    el.manualUsed.value !== "" && Number.isFinite(Number(el.manualUsed.value))
      ? Number(el.manualUsed.value)
      : usage.usedPercent;

  const { start, end, formWeekDays, now } = resolveWindow();
  if (used == null || !start || !end) {
    return { ok: false, used, start, end, weekDays: formWeekDays };
  }

  const totalMs = end - start;
  if (totalMs <= 0) {
    return { ok: false, used, start, end, weekDays: formWeekDays };
  }

  // True cycle length from Cursor bounds (usually exactly 7d).
  const weekDays = totalMs / 86400000;
  const elapsedMs = Math.min(Math.max(now - start, 0), totalMs);
  const remainMs = Math.max(end - now, 0);
  const expected = (elapsedMs / totalMs) * 100;
  const delta = used - expected;
  const remain = Math.max(0, 100 - used);
  const hoursLeft = remainMs / 3600000;
  const daysLeft = remainMs / 86400000;
  const evenPerDay = 100 / weekDays;
  const evenPerHour = 100 / (weekDays * 24);
  const neededPerHour = hoursLeft > 0 ? remain / hoursLeft : 0;
  const neededPerDay = daysLeft > 0 ? remain / daysLeft : remain;

  // Min soak hrs = floor. Smart window grows with leftover ÷ hard %/hr
  // (4h of Ultra hard work is not a full week of banked allowance).
  const burnHoursMin = Math.max(1, Number(el.burnHours.value) || 4);
  const soakRate = Math.max(1, Number(el.soakRate?.value) || 8);
  const stopAt = Math.min(100, Math.max(50, Number(burn.stopAt) || 99.5));
  const roomToStop = Math.max(0, stopAt - used);
  const hitStop = used >= stopAt - 0.05;
  const hoursNeededRaw = roomToStop / soakRate;
  const hoursNeeded = hoursNeededRaw * 1.15; // small slack so push isn't last second
  const burnHours = Math.min(
    Math.max(hoursLeft, burnHoursMin),
    Math.max(burnHoursMin, hoursNeeded)
  );
  const nearReset = hoursLeft <= burnHours + 1e-6;
  // Active soak only when forced or armed into the sized window.
  const inBurnWindow =
    !hitStop && (burn.forceNow || (burn.armed && nearReset));

  const catchUp = Math.max(0, -delta);
  const overBy = Math.max(0, delta);
  const banked = catchUp; // under even = unused budget vs time (can bank for burn)

  // Expected mark at end of current cycle-day (same clock as reset, e.g. 8:44 PM).
  const bucketMs = totalMs / 7;
  const dayIdx = Math.min(6, Math.max(0, Math.floor((now - start) / bucketMs)));
  const dayEndMs = dayIdx < 6 ? start + (dayIdx + 1) * bucketMs : end;
  const elapsedByDayEnd = Math.min(Math.max(dayEndMs - start, 0), totalMs);
  const expectedByDayEnd = (elapsedByDayEnd / totalMs) * 100;
  const toEvenByDayEnd = Math.max(0, expectedByDayEnd - used);

  // Single correct cruise target: spread remaining room over remaining time.
  // (Already includes catch-up vs evenPerDay — do not add catchUp again.)
  const todayTarget = inBurnWindow
    ? Math.min(remain, roomToStop)
    : Math.min(remain, neededPerDay);

  let rank = "on pace";
  let rankClass = "pace-on";
  let action = `Burn ~${todayTarget.toFixed(1)}% today`;
  if (hitStop) {
    rank = "burn complete";
    rankClass = "pace-ahead";
    action = `Stop line hit (~${stopAt}%) — leave the rest`;
  } else if (inBurnWindow) {
    rank = burn.forceNow ? "burn now" : "burn window";
    rankClass = "pace-on";
    action = `Soak ~${Math.min(remain, roomToStop).toFixed(1)}% to ${stopAt}%`;
  } else if (burn.armed) {
    rank = `armed · ~${burnHours.toFixed(1)}h window`;
    rankClass = "pace-on";
    const untilStart = Math.max(0, hoursLeft - burnHours);
    action =
      untilStart > 0.05
        ? `Cruise ~${todayTarget.toFixed(1)}% today; soak opens in ${untilStart.toFixed(1)}h (${roomToStop.toFixed(1)}% @ ${soakRate}%/hr)`
        : `Soak opening — ${roomToStop.toFixed(1)}% to stop @ ~${soakRate}%/hr`;
  } else if (delta <= -3) {
    rank = `${banked.toFixed(1)} pts under even (banked)`;
    rankClass = "pace-ahead";
    action = `Burn ~${todayTarget.toFixed(1)}% today to finish even`;
  } else if (delta >= 3) {
    rank = `${overBy.toFixed(1)} pts over even`;
    rankClass = "pace-behind";
    action = `Hold — soft cap ~${todayTarget.toFixed(1)}% today`;
  } else {
    action = `Burn ~${todayTarget.toFixed(1)}% today (on pace)`;
  }

  return {
    ok: true,
    used,
    expected,
    expectedByDayEnd,
    toEvenByDayEnd,
    dayEndMs,
    delta,
    remain,
    start,
    end,
    totalMs,
    elapsedMs,
    remainMs,
    hoursLeft,
    daysLeft,
    evenPerDay,
    evenPerHour,
    neededPerHour,
    neededPerDay,
    todayTarget,
    catchUp: banked,
    banked,
    overBy,
    burnHoursMin,
    burnHours,
    soakRate,
    hoursNeeded,
    nearReset,
    inBurnWindow,
    burnBudget: Math.min(remain, roomToStop),
    stopAt,
    roomToStop,
    hitStop,
    armed: burn.armed,
    forceNow: burn.forceNow,
    rank,
    rankClass,
    action,
    weekDays,
    formWeekDays,
  };
}
