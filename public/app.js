import { el, setStatus } from "./js/dom.js";
import { tasks, usage } from "./js/state.js";
import { loadLocal, loadTasks, persistTasks, saveLocal } from "./js/storage.js";
import { uid, toLocalInputValue } from "./js/format.js";
import { renderMetrics } from "./js/render.js";
import { syncFromCursor, readManualIntoUsage } from "./js/sync.js";
import {
  armBurn,
  burnNow,
  burnWantsPoll,
  disarmBurn,
  loadBurnConfig,
  readBurnControls,
  saveBurnConfig,
  schedulePreviewBurnTarget,
  tickBurn,
  wireRepoStack,
} from "./js/burn.js";

el.btnSync.addEventListener("click", () => syncFromCursor());
el.btnSaveManual.addEventListener("click", () => {
  readManualIntoUsage();
  renderMetrics();
  setStatus("Manual snapshot saved.", "ok");
});
el.btnAddTask.addEventListener("click", async () => {
  tasks.unshift({
    id: uid(),
    title: "",
    estPercent: 5,
    loop: true,
    done: false,
    notes: "",
  });
  await persistTasks();
  renderMetrics();
});

el.btnArmBurn?.addEventListener("click", async () => {
  readManualIntoUsage();
  await armBurn();
  await renderMetrics();
});
el.btnBurnNow?.addEventListener("click", async () => {
  readManualIntoUsage();
  await burnNow();
  await renderMetrics();
});
el.btnDisarmBurn?.addEventListener("click", async () => {
  await disarmBurn();
  await renderMetrics();
});
el.btnSaveBurnConfig?.addEventListener("click", () => saveBurnConfig());

el.burnTarget?.addEventListener("input", () => {
  schedulePreviewBurnTarget();
  renderMetrics();
});
el.burnTarget?.addEventListener("change", () => {
  saveBurnConfig({ quiet: true });
  schedulePreviewBurnTarget();
  renderMetrics();
});

["manualUsed", "manualDaysLeft", "manualReset", "weekDays", "burnHours", "soakRate", "burnStopAt"].forEach(
  (id) => {
    if (!el[id]) return;
    el[id].addEventListener("input", () => {
      if (id === "burnStopAt") readBurnControls();
      readManualIntoUsage();
      saveLocal();
      renderMetrics();
    });
  }
);

el.taskGrid.addEventListener("input", async (ev) => {
  const card = ev.target.closest(".task");
  if (!card) return;
  const id = card.dataset.id;
  const task = tasks.find((t) => t.id === id);
  if (!task) return;
  const act = ev.target.dataset.act;
  if (act === "title") task.title = ev.target.value;
  if (act === "est") task.estPercent = Number(ev.target.value) || 0;
  if (act === "notes") task.notes = ev.target.value;
  if (act === "done") task.done = ev.target.checked;
  await persistTasks();
  renderMetrics();
});

el.taskGrid.addEventListener("click", async (ev) => {
  const btn = ev.target.closest("button[data-act]");
  if (!btn) return;
  const card = btn.closest(".task");
  if (!card) return;
  const id = card.dataset.id;
  const idx = tasks.findIndex((t) => t.id === id);
  if (idx < 0) return;
  const act = btn.dataset.act;
  if (act === "delete") tasks.splice(idx, 1);
  if (act === "toggle-loop") tasks[idx].loop = !tasks[idx].loop;
  await persistTasks();
  renderMetrics();
});

loadLocal();
readBurnControls();
if (usage.usedPercent != null) {
  el.manualUsed.value = String(usage.usedPercent);
}
if (usage.cycleEndMs) {
  el.manualReset.value = toLocalInputValue(usage.cycleEndMs);
} else if (!el.manualDaysLeft.value) {
  el.manualDaysLeft.value = "5";
}

await loadTasks();
await loadBurnConfig();
wireRepoStack();
await renderMetrics();
schedulePreviewBurnTarget();
await syncFromCursor();
await tickBurn();
await renderMetrics();

setInterval(async () => {
  if (burnWantsPoll()) {
    await syncFromCursor();
    await tickBurn();
  } else {
    await renderMetrics();
  }
}, 15000);
