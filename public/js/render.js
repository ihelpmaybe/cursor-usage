import { el } from "./dom.js";
import { usage, openTaskStats } from "./state.js";
import { computePace } from "./pace.js";
import { fmtPct, fmtDuration } from "./format.js";
import { fetchDays, renderDayWheels } from "./days.js";
import { renderDayRing, renderRoomRing } from "./rings.js";
import { renderTasks } from "./tasks.js";
import { syncBurnButtons } from "./burn.js";

export async function renderMetrics() {
  const p = computePace();
  const used = p.used;
  const { planned, loopPlanned, oncePlanned } = openTaskStats();

  const bits = [];
  if (usage.planName) bits.push(usage.planName);
  if (used != null && !Number.isNaN(used)) bits.push(`${used.toFixed(1)}% week`);
  bits.push(usage.source || "manual");
  el.usedDetail.textContent = bits.join(" · ");

  renderRoomRing(used);

  if (el.barUsed) el.barUsed.style.width = `${Math.min(100, Math.max(0, used ?? 0))}%`;
  if (el.barExpected) {
    el.barExpected.style.width = `${Math.min(100, Math.max(0, p.ok ? p.expected : 0))}%`;
  }

  let dayBurn = null;
  let todayBucket = null;
  try {
    const days = await fetchDays();
    const today = days?.days?.find((d) => d.state === "today");
    if (today) todayBucket = today;
    if (today?.dayLeftPercent != null) dayBurn = today.dayLeftPercent;
    else if (today?.dayBurnPercent != null) dayBurn = today.dayBurnPercent;
    renderDayWheels(days);
  } catch {
    renderDayWheels(null);
  }

  renderDayRing(p, dayBurn, todayBucket);

  if (p.ok && p.end) {
    const when = new Date(p.end).toLocaleString(undefined, {
      weekday: "short",
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
    el.resetLine.textContent = `Resets ${when} · ${fmtDuration(p.remainMs)} left`;
  } else {
    el.resetLine.textContent = "Set reset time (or Sync) to unlock the call.";
  }

  if (p.ok) {
    el.todayAction.textContent = p.action;
    el.todayAction.className = `hero-action ${p.rankClass}`;
    el.paceRank.textContent = p.rank;
    el.paceRank.className = `hero-pace ${p.rankClass}`;
    el.paceDetail.textContent = `Even mark ${fmtPct(p.expected)} · you ${fmtPct(p.used)} · fair day ${p.evenPerDay.toFixed(1)}%`;
  } else {
    el.todayAction.textContent = "Sync to get today’s burn call";
    el.todayAction.className = "hero-action";
    el.paceRank.textContent = "need data";
    el.paceRank.className = "hero-pace";
    el.paceDetail.textContent = "Enter used % and reset time (or sync).";
  }

  const todayTarget = p.ok ? p.todayTarget : 0;
  const todayScale = Math.max(todayTarget, planned, 0.01);
  if (el.barTodayTarget) {
    el.barTodayTarget.style.width = `${Math.min(100, (todayTarget / todayScale) * 100)}%`;
  }
  if (el.barTodayDone) {
    el.barTodayDone.style.width = `${Math.min(100, (planned / todayScale) * 100)}%`;
  }
  if (el.todayMeterLabel) {
    el.todayMeterLabel.textContent = p.ok
      ? `target ${todayTarget.toFixed(1)}% · tasks ${planned.toFixed(1)}%`
      : "—";
  }

  const hot = Boolean(p.ok && p.inBurnWindow);
  el.burnPanel.classList.toggle("burn-hot", hot);
  el.hero?.classList.toggle("burn-hot", hot);
  const pointed = (el.burnTarget?.value || "").trim();
  const pointName = pointed
    ? pointed.replace(/[\\/]+$/, "").split(/[\\/]/).pop()
    : "the pointed app";
  if (el.burnPlanLine) {
    if (!p.ok) {
      el.burnPlanLine.textContent = "Sync to size the end-of-week soak.";
    } else if (p.hitStop) {
      el.burnPlanLine.textContent = `Already at the stop line (~${p.stopAt}%).`;
    } else {
      const until = Math.max(0, p.hoursLeft - p.burnHours);
      el.burnPlanLine.textContent =
        until > 0.05
          ? `With ${p.roomToStop.toFixed(1)}% left to ${p.stopAt}%, soak should run about ${p.burnHours.toFixed(1)} hours — so it opens in ~${until.toFixed(1)}h.`
          : `With ${p.roomToStop.toFixed(1)}% left to ${p.stopAt}%, soak should be running now (~${p.burnHours.toFixed(1)}h of work).`;
    }
  }
  if (p.ok && p.hitStop) {
    el.burnHint.textContent = `Stop line (~${p.stopAt}%) hit. Disarm or raise the stop %.`;
  } else if (p.ok && p.inBurnWindow) {
    el.burnHint.textContent = `Burning ${pointName} — ${fmtDuration(p.remainMs)} left to ~${p.stopAt}%.`;
  } else if (p.ok && p.armed) {
    el.burnHint.textContent = `Armed on ${pointName}. Use the week; the soak starts when that plan line says.`;
  } else if (p.ok && p.nearReset) {
    el.burnHint.textContent = `Soak time — Arm or Burn now on ${pointName}.`;
  } else if (p.ok) {
    el.burnHint.textContent = `Cruise the week. Point a target and arm once; leftover % sets how early soak starts.`;
  }

  syncBurnButtons(p);

  const rows = [];
  if (p.ok) {
    rows.push(["Today’s target", `${p.todayTarget.toFixed(1)}%`]);
    if (p.banked > 0.05) {
      rows.push(["Under even (banked)", `${p.banked.toFixed(1)} pts`]);
    } else if (p.overBy > 0.05) {
      rows.push(["Over even", `${p.overBy.toFixed(1)} pts`]);
    } else {
      rows.push(["Vs even", "flat"]);
    }
    rows.push(["Even / day", `${p.evenPerDay.toFixed(1)}%`]);
    rows.push(["To even by day cut", `${p.toEvenByDayEnd.toFixed(1)}%`]);
  }
  rows.push(["Once tasks", `${oncePlanned.toFixed(1)}%`]);
  rows.push(["Loop tasks", `${loopPlanned.toFixed(1)}%`]);
  if (p.ok) {
    rows.push(["Tasks vs today", `${(planned - p.todayTarget).toFixed(1)} pts`]);
    rows.push(["Week after tasks", `${(p.remain - planned).toFixed(1)}%`]);
  }

  el.burnStats.innerHTML = rows
    .map(([k, v]) => `<li><span class="k">${k}</span><span class="v">${v}</span></li>`)
    .join("");

  renderTasks(p, planned);
}
