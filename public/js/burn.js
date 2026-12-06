import { el, setStatus } from "./dom.js";
import { burn, tasks, patchBurn } from "./state.js";
import { computePace } from "./pace.js";
import { persistTasks, saveLocal } from "./storage.js";
import { fmtDuration } from "./format.js";

export const SOAK_ID = "soak-remainder";

function stopAtValue() {
  const raw = el.burnStopAt ? Number(el.burnStopAt.value) : burn.stopAt;
  return Math.min(100, Math.max(50, Number.isFinite(raw) ? raw : 99.5));
}

export function burnTargetValue() {
  return (el.burnTarget?.value || "").trim();
}

export function targetLabel(path = burnTargetValue()) {
  if (!path) return "no target";
  const parts = path.replace(/[\\/]+$/, "").split(/[\\/]/);
  return parts[parts.length - 1] || path;
}

export function readBurnControls() {
  patchBurn({ stopAt: stopAtValue() });
}

export function persistBurnLocal() {
  saveLocal();
}

/** Keep one loop task sized to room left until stop %. */
export async function ensureSoakTask(pace = computePace()) {
  if (!pace.ok) return;
  const budget = Math.max(0.5, Number(pace.burnBudget.toFixed(1)));
  const label = targetLabel();
  const title = `Soak remainder → ${label}`;
  let soak = tasks.find((t) => t.id === SOAK_ID);
  if (!soak) {
    tasks.unshift({
      id: SOAK_ID,
      title,
      estPercent: budget,
      loop: true,
      done: false,
      notes: `Pointed burn to ~${pace.stopAt}% on ${burnTargetValue() || "(set target)"}`,
    });
  } else {
    soak.estPercent = budget;
    soak.loop = true;
    soak.done = false;
    soak.title = title;
    soak.notes = `Pointed burn to ~${pace.stopAt}% on ${burnTargetValue() || "(set target)"}`;
  }
  await persistTasks();
}

export async function clearSoakDone() {
  const soak = tasks.find((t) => t.id === SOAK_ID);
  if (!soak) return;
  soak.done = true;
  await persistTasks();
}

export async function tryLaunchScript() {
  if (burn.scriptLaunched) return;
  const target = burnTargetValue();
  if (!target) {
    setStatus("Set a burn target folder before soaking.", "err");
    return;
  }
  try {
    await saveBurnConfig({ quiet: true });
    const res = await fetch("/api/burn/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ target }),
    });
    const data = await res.json();
    patchBurn({ scriptLaunched: true });
    persistBurnLocal();
    if (data.skipped) {
      setStatus(
        `Burning plan on ${targetLabel(target)} — no runner script configured.`,
        "ok"
      );
      return;
    }
    if (data.ok) {
      const issues =
        data.issueCount != null ? ` · ${data.issueCount} open Issues` : "";
      const mode = data.mode === "github-soak" ? " · GitHub soak" : "";
      setStatus(
        `Burn runner started on ${targetLabel(data.slug || data.localPath || target)} (pid ${data.pid})${mode}${issues}.`,
        "ok"
      );
      return;
    }
    setStatus(`Burn runner: ${data.error || "failed"}`, "err");
  } catch (err) {
    patchBurn({ scriptLaunched: true });
    setStatus(`Burn runner error: ${err?.message || err}`, "err");
  }
}

export function updateBurnArmStatus(pace = computePace()) {
  if (!el.burnArmStatus) return;
  const tgt = targetLabel();
  if (!pace.ok) {
    el.burnArmStatus.textContent = "Sync or set reset time to arm a burn.";
    return;
  }
  if (!burnTargetValue() && (burn.armed || burn.forceNow || pace.nearReset)) {
    el.burnArmStatus.textContent = "Point a burn target folder first.";
    return;
  }
  if (pace.hitStop) {
    el.burnArmStatus.textContent = `Stop line reached (~${pace.stopAt}%). Disarm when ready.`;
    return;
  }
  if (pace.inBurnWindow) {
    el.burnArmStatus.textContent = `BURNING ${tgt} · ${pace.burnBudget.toFixed(1)}% room to ${pace.stopAt}% · ${fmtDuration(pace.remainMs)} left`;
    return;
  }
  if (burn.armed) {
    const untilMs = Math.max(0, pace.remainMs - pace.burnHours * 3600000);
    el.burnArmStatus.textContent = `Armed → ${tgt} · soak opens in ${fmtDuration(untilMs)} · about ${pace.burnHours.toFixed(1)}h of work to ${pace.stopAt}%`;
    return;
  }
  if (pace.nearReset) {
    el.burnArmStatus.textContent = `Soak time — Arm or Burn now on ${tgt}.`;
    return;
  }
  el.burnArmStatus.textContent = `Cruise the week. Arm when you want auto-soak on ${tgt}.`;
}

export function syncBurnButtons(pace = computePace()) {
  const active = Boolean(pace.ok && pace.inBurnWindow);
  patchBurn({ active });
  const noTarget = !burnTargetValue();
  if (el.btnArmBurn) {
    el.btnArmBurn.textContent = burn.armed ? "Armed ✓" : "Arm end burn";
    el.btnArmBurn.classList.toggle("armed", burn.armed);
    el.btnArmBurn.disabled = burn.forceNow || noTarget;
  }
  if (el.btnBurnNow) {
    el.btnBurnNow.textContent = burn.forceNow ? "Burning…" : "Burn now";
    el.btnBurnNow.disabled = Boolean(pace.ok && pace.hitStop) || noTarget;
  }
  if (el.btnDisarmBurn) {
    el.btnDisarmBurn.hidden = !(burn.armed || burn.forceNow);
  }
  updateBurnArmStatus(pace);
}

/** Advance burn state after a sync/render. Caller handles Cursor sync. */
export async function tickBurn() {
  readBurnControls();
  let pace = computePace();
  const wasActive = burn.active;

  if (pace.ok && pace.hitStop && (burn.forceNow || burn.armed)) {
    await clearSoakDone();
    patchBurn({ forceNow: false, armed: false, active: false });
    persistBurnLocal();
    setStatus(`Burn complete at ${pace.used.toFixed(1)}% (stop ${pace.stopAt}%).`, "ok");
    syncBurnButtons(computePace());
    return { pace: computePace(), entered: false, completed: true };
  }

  const should = Boolean(pace.ok && pace.inBurnWindow && burnTargetValue());
  if (should && !wasActive) {
    await ensureSoakTask(pace);
    await tryLaunchScript();
    pace = computePace();
  } else if (should) {
    await ensureSoakTask(pace);
    pace = computePace();
  }

  syncBurnButtons(pace);
  return { pace, entered: should && !wasActive, completed: false };
}

export function burnWantsPoll() {
  return Boolean(burn.armed || burn.forceNow);
}

export async function armBurn() {
  if (!burnTargetValue()) {
    setStatus("Point a burn target first (folder, repo, or GitHub user).", "err");
    return computePace();
  }
  readBurnControls();
  await saveBurnConfig({ quiet: true });
  patchBurn({ armed: true, forceNow: false, scriptLaunched: false });
  persistBurnLocal();
  const { pace, entered } = await tickBurn();
  setStatus(
    entered
      ? `Burn window open — soaking ${targetLabel()}.`
      : `Armed — cruise until the sized soak window, then soak ${targetLabel()} (grows with leftover %).`,
    "ok"
  );
  return pace;
}

export async function burnNow() {
  if (!burnTargetValue()) {
    setStatus("Point a burn target first (folder, repo, or GitHub user).", "err");
    return computePace();
  }
  readBurnControls();
  await saveBurnConfig({ quiet: true });
  patchBurn({ forceNow: true, armed: true, scriptLaunched: false });
  persistBurnLocal();
  await tickBurn();
  setStatus(`Burn now — soaking remaining usage on ${targetLabel()}.`, "ok");
  return computePace();
}

export async function disarmBurn() {
  patchBurn({
    armed: false,
    forceNow: false,
    active: false,
    scriptLaunched: false,
  });
  persistBurnLocal();
  syncBurnButtons(computePace());
  setStatus("Burn disarmed.", "ok");
}

export async function loadBurnConfig() {
  try {
    const res = await fetch("/api/burn/config");
    const data = await res.json();
    if (!data?.ok) return;
    if (typeof data.command === "string" && el.burnCommand) {
      el.burnCommand.value = data.command;
    }
    if (typeof data.target === "string" && el.burnTarget && !el.burnTarget.value) {
      el.burnTarget.value = data.target;
    }
  } catch {
    /* optional */
  }
}

/** @type {{ slug: string, name?: string, description?: string, on: boolean }[]} */
let repoStackState = [];

function readStackFromDom() {
  if (!el.repoStack || el.repoStack.hidden) return repoStackState;
  const cards = [...el.repoStack.querySelectorAll(".repo-card")];
  return cards.map((card) => ({
    slug: card.dataset.slug,
    name: card.dataset.name || card.dataset.slug,
    description: card.dataset.description || "",
    on: Boolean(card.querySelector('input[type="checkbox"]')?.checked),
  }));
}

function renderRepoStack(repos) {
  if (!el.repoStack) return;
  repoStackState = Array.isArray(repos) ? repos.map((r) => ({ ...r, on: r.on !== false })) : [];
  if (!repoStackState.length) {
    el.repoStack.hidden = true;
    el.repoStack.innerHTML = "";
    return;
  }
  el.repoStack.hidden = false;
  el.repoStack.innerHTML = repoStackState
    .map(
      (r, idx) => `<article class="repo-card ${r.on ? "" : "off"}" data-slug="${r.slug}" data-name="${r.name || ""}" data-description="${(r.description || "").replace(/"/g, "&quot;")}">
      <input type="checkbox" data-act="on" ${r.on ? "checked" : ""} aria-label="Include ${r.slug}" />
      <span class="name" title="${r.slug}">${r.name || r.slug}</span>
      <button type="button" class="rank-btn" data-act="up" data-idx="${idx}" aria-label="Move up">↑</button>
      <button type="button" class="rank-btn" data-act="down" data-idx="${idx}" aria-label="Move down">↓</button>
    </article>`
    )
    .join("");
}

export function wireRepoStack() {
  if (!el.repoStack || el.repoStack.dataset.wired) return;
  el.repoStack.dataset.wired = "1";
  el.repoStack.addEventListener("change", async (ev) => {
    if (ev.target.matches('input[type="checkbox"]')) {
      const card = ev.target.closest(".repo-card");
      card?.classList.toggle("off", !ev.target.checked);
      repoStackState = readStackFromDom();
      await saveBurnConfig({ quiet: true });
    }
  });
  el.repoStack.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-act]");
    if (!btn) return;
    const idx = Number(btn.dataset.idx);
    if (!Number.isFinite(idx)) return;
    const list = readStackFromDom();
    if (btn.dataset.act === "up" && idx > 0) {
      [list[idx - 1], list[idx]] = [list[idx], list[idx - 1]];
    }
    if (btn.dataset.act === "down" && idx < list.length - 1) {
      [list[idx + 1], list[idx]] = [list[idx], list[idx + 1]];
    }
    renderRepoStack(list);
    await saveBurnConfig({ quiet: true });
  });
}

export async function saveBurnConfig({ quiet = false } = {}) {
  try {
    const priority = readStackFromDom().map((r) => ({
      slug: r.slug,
      on: Boolean(r.on),
    }));
    const res = await fetch("/api/burn/config", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        command: (el.burnCommand?.value || "").trim(),
        target: burnTargetValue(),
        stopAt: stopAtValue(),
        priority,
      }),
    });
    const data = await res.json();
    if (!data.ok) {
      if (!quiet) setStatus(`Burn config save failed: ${data.error || "unknown"}`, "err");
      return;
    }
    if (quiet) return;
    setStatus(
      data.command
        ? `Runner saved · target ${targetLabel(data.target || burnTargetValue())}.`
        : `Target saved (${targetLabel(data.target || burnTargetValue())}) · stack/Issues drive the soak.`,
      "ok"
    );
  } catch (err) {
    if (!quiet) setStatus(`Burn config error: ${err?.message || err}`, "err");
  }
}

let previewTimer = null;

export async function previewBurnTarget() {
  const target = burnTargetValue();
  if (!el.burnTargetHint) return;
  if (!target) {
    el.burnTargetHint.textContent =
      "User/org → repo priority stack. One repo → open Issues. Folder → local soak.";
    renderRepoStack([]);
    return;
  }
  const looksLocal = /[\\/]/.test(target) || /^[A-Za-z]:/.test(target);
  if (looksLocal) {
    el.burnTargetHint.textContent =
      "Local folder — soak runs your runner (or plan-only) on this path.";
    renderRepoStack([]);
    return;
  }
  el.burnTargetHint.textContent = "Looking up GitHub…";
  try {
    const res = await fetch(`/api/burn/preview?target=${encodeURIComponent(target)}`);
    const data = await res.json();
    if (!data.ok) {
      el.burnTargetHint.textContent = `GitHub resolve failed: ${data.error || "unknown"}`;
      renderRepoStack([]);
      return;
    }
    if (data.kind === "github-owner") {
      renderRepoStack(data.repos || []);
      const on = data.enabled_count ?? (data.repos || []).filter((r) => r.on !== false).length;
      el.burnTargetHint.textContent = `${data.owner} → ${data.repo_count || 0} repos · ${on} enabled (top of stack first). Toggle + ↑↓ to prioritize.`;
      return;
    }
    renderRepoStack([]);
    const n = data.issue_count ?? (data.issues || []).length;
    const err = data.issues_ok === false ? ` · Issues: ${data.issues_error || "gh failed"}` : "";
    el.burnTargetHint.textContent = `${data.slug} → ${n} open Issue(s) as the soak queue${err}.`;
  } catch (err) {
    el.burnTargetHint.textContent = `Preview error: ${err?.message || err}`;
    renderRepoStack([]);
  }
}

export function schedulePreviewBurnTarget() {
  if (previewTimer) clearTimeout(previewTimer);
  previewTimer = setTimeout(() => {
    previewBurnTarget();
  }, 450);
}
