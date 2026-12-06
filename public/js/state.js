/** @typedef {{ usedPercent: number|null, cycleStartMs: number|null, cycleEndMs: number|null, source: string, planName?: string, autoPercent?: number|null, apiPercent?: number|null, fetchedAt?: string }} UsageState */
/** @typedef {{ id: string, title: string, estPercent: number, loop: boolean, done: boolean, notes: string }} Task */
/** @typedef {{ armed: boolean, forceNow: boolean, stopAt: number, scriptLaunched: boolean, active: boolean }} BurnState */

/** @type {UsageState} */
export let usage = {
  usedPercent: null,
  cycleStartMs: null,
  cycleEndMs: null,
  source: "none",
};

/** @type {Task[]} */
export let tasks = [];

/** @type {BurnState} */
export let burn = {
  armed: false,
  forceNow: false,
  stopAt: 99.5,
  scriptLaunched: false,
  active: false,
};

/** @param {UsageState} next */
export function setUsage(next) {
  usage = next;
}

/** @param {Task[]} next */
export function setTasks(next) {
  tasks = next;
}

/** @param {Partial<BurnState>} patch */
export function patchBurn(patch) {
  burn = { ...burn, ...patch };
}

export function openTaskStats() {
  const open = tasks.filter((t) => !t.done);
  const planned = open.reduce((s, t) => s + (Number(t.estPercent) || 0), 0);
  const loopPlanned = open
    .filter((t) => t.loop)
    .reduce((s, t) => s + (Number(t.estPercent) || 0), 0);
  return { open, planned, loopPlanned, oncePlanned: planned - loopPlanned };
}
