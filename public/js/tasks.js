import { el } from "./dom.js";
import { tasks } from "./state.js";
import { escapeAttr } from "./format.js";
import { computePace } from "./pace.js";

function taskFitClass(task, todayTarget, remain, inBurn) {
  if (task.done) return "done";
  const est = Number(task.estPercent) || 0;
  if (inBurn) {
    if (remain == null) return "";
    return est <= remain ? "fit-good" : "fit-over";
  }
  if (todayTarget == null) return "";
  return est <= todayTarget ? "fit-good" : "fit-soft";
}

export function renderTasks(pace = computePace(), planned = null) {
  const remain = pace.ok ? pace.remain : null;
  const todayTarget = pace.ok ? pace.todayTarget : null;
  const open = tasks.filter((t) => !t.done);
  const sum =
    planned ?? open.reduce((s, t) => s + (Number(t.estPercent) || 0), 0);

  if (pace.ok) {
    const vs = sum - pace.todayTarget;
    el.taskSummary.textContent = pace.inBurnWindow
      ? `${open.length} open · ${sum.toFixed(1)}% vs ${remain.toFixed(1)}% room — burn it`
      : `${open.length} open · ${sum.toFixed(1)}% lined up vs ${pace.todayTarget.toFixed(1)}% today` +
        (vs > 0.5 ? " — over today’s call (ok if catching up)" : " — covers the day");
  } else {
    el.taskSummary.textContent = `${open.length} open · ${sum.toFixed(1)}% estimated`;
  }

  const ranked = [...tasks].sort((a, b) => {
    if (a.done !== b.done) return a.done ? 1 : -1;
    if (pace.ok && pace.inBurnWindow) {
      if (a.loop !== b.loop) return a.loop ? -1 : 1;
    } else if (a.loop !== b.loop) {
      return a.loop ? 1 : -1;
    }
    return (Number(a.estPercent) || 0) - (Number(b.estPercent) || 0);
  });

  el.taskGrid.innerHTML = ranked
    .map((task) => {
      const fit = taskFitClass(
        task,
        todayTarget,
        remain,
        Boolean(pace.ok && pace.inBurnWindow)
      );
      return `<article class="task ${fit}" data-id="${task.id}">
        <input type="checkbox" data-act="done" ${task.done ? "checked" : ""} aria-label="Done" />
        <input type="text" data-act="title" value="${escapeAttr(task.title)}" placeholder="Task" />
        <input type="number" data-act="est" min="0" max="100" step="0.5" value="${Number(task.estPercent) || 0}" title="Est %" aria-label="Est percent" />
        <button type="button" class="chip ${task.loop ? "loop" : ""}" data-act="toggle-loop">${task.loop ? "loop" : "once"}</button>
        <button type="button" class="x" data-act="delete" aria-label="Remove">×</button>
      </article>`;
    })
    .join("");
}
