function $(id) {
  return document.getElementById(id);
}

/** Cached element map — call once after DOM ready. */
export const el = {
  status: $("status"),
  usedDetail: $("usedDetail"),
  todayAction: $("todayAction"),
  paceRank: $("paceRank"),
  paceDetail: $("paceDetail"),
  resetLine: $("resetLine"),
  daysNote: $("daysNote"),
  todayMeterLabel: $("todayMeterLabel"),
  barTodayTarget: $("barTodayTarget"),
  barTodayDone: $("barTodayDone"),
  burnHours: $("burnHours"),
  soakRate: $("soakRate"),
  burnPanel: $("burnPanel"),
  burnHint: $("burnHint"),
  burnStats: $("burnStats"),
  burnStopAt: $("burnStopAt"),
  burnTarget: $("burnTarget"),
  burnTargetHint: $("burnTargetHint"),
  repoStack: $("repoStack"),
  burnPlanLine: $("burnPlanLine"),
  burnArmStatus: $("burnArmStatus"),
  burnCommand: $("burnCommand"),
  manualUsed: $("manualUsed"),
  manualDaysLeft: $("manualDaysLeft"),
  manualReset: $("manualReset"),
  weekDays: $("weekDays"),
  taskGrid: $("taskGrid"),
  taskSummary: $("taskSummary"),
  btnSync: $("btnSync"),
  btnSaveManual: $("btnSaveManual"),
  btnAddTask: $("btnAddTask"),
  btnArmBurn: $("btnArmBurn"),
  btnBurnNow: $("btnBurnNow"),
  btnDisarmBurn: $("btnDisarmBurn"),
  btnSaveBurnConfig: $("btnSaveBurnConfig"),
  barUsed: $("barUsed"),
  barExpected: $("barExpected"),
  hero: $("hero"),
  ringTime: $("ringTime"),
  ringTodayUsed: $("ringTodayUsed"),
  timeLeft: $("timeLeft"),
  timeLeftLabel: $("timeLeftLabel"),
  ringRoom: $("ringRoom"),
  roomLeft: $("roomLeft"),
};

export function setStatus(msg, kind = "") {
  el.status.textContent = msg || "";
  el.status.className = `status ${kind}`.trim();
}
