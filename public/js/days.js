import { el } from "./dom.js";

const OUTER = 326.73;
const INNER = 226.08;

function setRing(circle, pct, circ) {
  if (!circle) return;
  const t = Math.min(100, Math.max(0, Number(pct) || 0)) / 100;
  circle.style.strokeDasharray = String(circ);
  circle.style.strokeDashoffset = String(circ * (1 - t));
}

/** Full ring = that day’s full 100/7 still available. */
function leftFill(day) {
  const budget = day.dayTargetPercent || 100 / 7;
  const left = day.dayLeftPercent ?? day.dayBurnPercent ?? 0;
  if (!(budget > 0)) return 0;
  return Math.min(100, Math.max(0, (left / budget) * 100));
}

function fmtCenter(day) {
  const left = Number(day.dayLeftPercent ?? day.dayBurnPercent);
  if (!Number.isFinite(left)) return "—";
  if (left < 0.05) return "0";
  return left < 10 ? left.toFixed(1) : left.toFixed(0);
}

function wheelSvg(day) {
  const timeLeft = day.timeLeftPercent ?? 0;
  const fill = leftFill(day);
  const empty = (day.dayLeftPercent ?? 0) < 0.05 ? " empty" : "";
  const tip = [
    day.date,
    `day share ${day.dayTargetPercent}% (100/7)`,
    `left ${day.dayLeftPercent ?? 0}%`,
    `eaten ${day.dayEatenPercent ?? 0}%`,
  ].join(" · ");

  return `<article class="day-wheel ${day.state || ""}${empty}" data-day="${day.index}" title="${tip}">
    <svg viewBox="0 0 120 120" aria-hidden="true">
      <circle class="ring-track outer" cx="60" cy="60" r="52" />
      <circle class="ring-day-time" cx="60" cy="60" r="52"
        stroke-dasharray="${OUTER}" stroke-dashoffset="${OUTER * (1 - Math.min(1, timeLeft / 100))}" />
      <circle class="ring-track inner" cx="60" cy="60" r="36" />
      <circle class="ring-day-used" cx="60" cy="60" r="36"
        stroke-dasharray="${INNER}" stroke-dashoffset="${INNER * (1 - Math.min(1, fill / 100))}" />
    </svg>
    <div class="ring-readout">
      <p class="big">${fmtCenter(day)}</p>
      <p class="ring-label">${day.label}</p>
    </div>
  </article>`;
}

export async function fetchDays() {
  const res = await fetch("/api/days", { cache: "no-store" });
  return res.json();
}

export function renderDayWheels(daysPayload) {
  const host = document.getElementById("dayWheels");
  if (!host) return;

  if (!daysPayload?.ok || !Array.isArray(daysPayload.days)) {
    host.innerHTML = "";
    if (el.daysNote) el.daysNote.textContent = "";
    return;
  }

  const days = daysPayload.days;
  host.innerHTML = days.map((d) => wheelSvg(d)).join("");

  host.querySelectorAll(".day-wheel").forEach((node, i) => {
    const d = days[i];
    setRing(node.querySelector(".ring-day-time"), d.timeLeftPercent ?? 0, OUTER);
    setRing(node.querySelector(".ring-day-used"), leftFill(d), INNER);
  });

  if (el.daysNote) {
    const even = (daysPayload.evenPerDay ?? 100 / 7).toFixed(1);
    const leftSum = days.reduce((a, d) => a + (Number(d.dayLeftPercent) || 0), 0);
    el.daysNote.textContent = [
      `used ${daysPayload.usedPercent?.toFixed(1)}%`,
      `left ${daysPayload.remainPercent?.toFixed(1)}% (bars sum ${leftSum.toFixed(1)}%)`,
      `daily ${even}% (100/7)`,
    ].join(" · ");
  }
}
