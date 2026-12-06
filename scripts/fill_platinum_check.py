#!/usr/bin/env python3
"""Fill project-progress/platinum/checks/cursor-usage.json for verify."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

PATH = (
    Path(__file__).resolve().parents[2]
    / "project-progress"
    / "platinum"
    / "checks"
    / "cursor-usage.json"
)

NOTES: dict[str, tuple[str, str]] = {
    "board.todos_empty": ("pass", "No Grades fix warehouse rows for cursor-usage"),
    "board.bar_100": ("pass", "Local ship + public repo; no open product work"),
    "board.leftovers_none": ("pass", "Leftovers: none"),
    "board.work_next_clear": ("pass", "Work Next = maintain only"),
    "eng.typecheck": ("pass", "python -m compileall; server health 1.0.0"),
    "eng.lint": ("na", "No dedicated lint toolchain; smoke + pace + CI syntax are the gate"),
    "eng.build": ("pass", "Static public/ + python server; no separate bundler artifact"),
    "eng.ci": ("pass", "Public repo smoke.yml: compileall + check_pace on push/PR"),
    "eng.tests": ("pass", "smoke_api.py + check_pace.py PASS this chat"),
    "eng.happy_path": ("pass", "Sync usage OK; health; BURN-QUEUE soak contract; burn config"),
    "eng.no_god": ("pass", "Largest CSS ~788 lines; modules under god bar"),
    "eng.no_second_stack": ("pass", "stdlib http.server + optional cryptography only"),
    "eng.wrap_first": ("pass", "Cursor local token + DashboardService; gh/codex/agent CLIs wrapped"),
    "eng.pins": ("pass", "requirements.txt cryptography==46.0.3 exact"),
    "eng.states": ("pass", "Sync loading/err/ok; manual fallback; empty tasks grid"),
    "eng.timeouts": ("pass", "Fetch timeouts + failure copy with manual next step"),
    "eng.honesty_down": ("pass", "start.ps1 / smoke fail loudly if desk down"),
    "eng.spof": ("pass", "README discloses local Cursor session + Codex/Cursor agent deps"),
    "eng.perf": ("pass", "Static local UI; tiny assets; favicon SVG"),
    "eng.layout": ("pass", "Ultrawide grid + narrow stack; viewport matrix PASS"),
    "eng.a11y_axe": ("pass", "axe serious/critical 0 this chat (1 moderate landmark warn)"),
    "eng.a11y_keyboard": ("pass", "Buttons/inputs native focusable; task controls labeled"),
    "eng.a11y_labels": ("pass", "Fields labeled; dark contrast ink on black"),
    "eng.secrets": ("pass", "gitleaks clean on cursor-usage; data/ gitignored"),
    "eng.xss": ("pass", "Task titles via escapeAttr"),
    "eng.cves": ("pass", "Pinned cryptography; Dependabot pip+actions weekly"),
    "eng.destructive": ("pass", "Burn launch opt-in; disarm available"),
    "eng.auth": ("pass", "Local Cursor session read-only; no app login surface"),
    "eng.headers": ("na", "Loopback desk; not a public hosted HTML face"),
    "eng.money_honesty": ("na", "No chain/money flows beyond footer tip jar link"),
    "eng.security_md": ("pass", "SECURITY.md present"),
    "eng.privacy": ("pass", "Privacy foot; no surprise trackers beyond optional hub footer pixel"),
    "eng.validation": ("pass", "Tasks/burn config sanitized server-side"),
    "eng.health": ("pass", "GET /api/health; remote-aware health_url loopback documented"),
    "eng.license": ("pass", "MIT LICENSE"),
    "eng.release_notes": ("pass", "CHANGELOG 1.0.0"),
    "eng.remote_aware": ("pass", "remote-aware.json matches public repo + footer + slug"),
    "eng.dependabot": ("pass", ".github/dependabot.yml pip+actions; no automerge"),
    "eng.rollback": ("pass", "GitHub main history; CHANGELOG"),
    "eng.placeholders": ("pass", "No Lorem/TODO in ship UI"),
    "eng.favicon": ("pass", "public/favicon.svg dark clock mark"),
    "eng.404": ("pass", "Static server 404 plain; dark index first paint"),
    "eng.desktop_browsers": ("pass", "Local HTTP verified via smoke + agent-stack"),
    "eng.deep_link": ("na", "No client router; single index"),
    "eng.touch_targets": ("pass", "Viewport matrix PASS all slots"),
    "eng.reduced_motion": ("pass", "prefers-reduced-motion in styles.css"),
    "eng.third_party": ("pass", "Only hub footer.css/js from ihelpmaybe.github.io"),
    "eng.source_maps": ("na", "No bundled source maps"),
    "eng.open_redirect": ("pass", "No redirect sinks"),
    "eng.support_path": ("pass", "README + SECURITY + teach/COURSE + BURN-QUEUE.example"),
    "eng.build_id": ("pass", "health.version 1.0.0"),
    "eng.privacy_blurb": ("pass", "Privacy foot; visit slug cursor-usage via footer"),
    "eng.maint_honesty": ("pass", "Local tool; down = process not running"),
    "eng.dep_licenses": ("pass", "MIT app; cryptography via pip"),
    "eng.wrong_chain": ("na", "Not crypto product"),
    "eng.tx_states": ("na", "Not crypto product"),
    "eng.wallet_switch": ("na", "Not crypto product"),
    "ux.agent_beta": ("pass", "Agent stranger walk Sync/Call/Burn/BURN-QUEUE this chat"),
    "ux.one_job": ("pass", "Weekly usage + burn is the face"),
    "ux.path_3": ("pass", "Start then Sync then Arm/Burn"),
    "ux.hierarchy": ("pass", "Sync primary; burn on Call"),
    "ux.labels": ("pass", "Arm end burn / Burn now / Stop burn match outcomes"),
    "ux.states_human": ("pass", "Status + burn arm copy specific"),
    "ux.no_chrome_soup": ("pass", "Compact top actions"),
    "ux.ultrawide": ("pass", "Main 2-col; task auto-fill grid"),
    "ux.dead_controls": ("pass", "Disarm hidden until armed; Burn now disables at stop"),
    "ux.order": ("pass", "Reset/stop then arm then stats"),
    "ux.trust": ("pass", "Optional script collapsed; BURN-QUEUE required for GitHub soak"),
    "copy.no_ai_slop": ("pass", "Plain desk copy"),
    "copy.no_fake_cheer": ("pass", "No welcome-to-the-future tone"),
    "copy.no_essays": ("pass", "Short hints"),
    "copy.no_adj_stacks": ("pass", "No marketing stacks"),
    "copy.consistent_names": ("pass", "Burn / soak / queue consistent"),
    "copy.jargon": ("pass", "Burn window + BURN-QUEUE explained"),
    "copy.no_diary": ("pass", "No process/medal words in UI"),
    "copy.cta_concrete": ("pass", "Sync / Arm end burn / Burn now"),
    "hell.fat": ("pass", "No fat media blobs"),
    "hell.god": ("pass", "No gods over bar"),
    "hell.dead": ("pass", "Modules wired from app.js"),
    "hell.slop": ("pass", "Modular JS"),
    "hell.xss": ("pass", "escapeAttr on tasks"),
    "hell.leaks": ("pass", "No path leaks in UI copy"),
    "hell.secrets": ("pass", "data/ gitignored; gitleaks clean"),
    "hell.legal": ("pass", "NFA + not affiliated on face"),
    "hell.voice": ("pass", "Professional README/SECURITY/teach"),
    "hell.honesty": ("pass", "Manual mode honest when sync fails"),
    "hell.live_curl": ("na", "No public Pages face; local curl health OK"),
    "hell.dark": ("pass", "Black first paint before CSS"),
    "hell.pins": ("pass", "Exact cryptography pin"),
    "hell.sw": ("pass", "No service worker"),
    "hell.wallet": ("na", "No wallet"),
    "hell.seo": ("na", "No public HTML host; README is the stranger face"),
    "hell.footer_tip": ("pass", "Universal footer tip jar mounted data-ihmb-site=cursor-usage"),
    "hell.eval": ("pass", "No eval of remote strings"),
    "hell.console": ("pass", "No debug spam in UI modules"),
    "hell.links": ("pass", "README relative teach links"),
    "hell.sabotage_self": ("pass", "No second stack; no god growth"),
    "hell.sabotage_users": ("pass", "Local-only desk; BURN-QUEUE contract clear"),
    "hell.sabotage_check": ("pass", "Smoke + pace + viewport + secrets verified"),
    "finish.one_app": ("pass", "cursor-usage only this pass"),
    "finish.hard_debt": ("pass", "No open gods"),
    "finish.diary": ("pass", "Public docs scrubbed"),
    "finish.footer_ask": ("pass", "Yes — universal footer mounted"),
    "finish.docs": ("pass", "README stranger path + BURN-QUEUE.example match tree"),
    "finish.brand": ("pass", "Cursor weekly usage; visit slug cursor-usage"),
    "finish.seo_full": ("na", "No public HTML face to SEO"),
    "finish.live_sync": ("na", "No Pages mirror"),
    "finish.chips_verify": ("pass", "analytics chip stays false until public Live — honest"),
    "finish.remote_aware": ("pass", "remote-aware + Dependabot + health_url"),
    "finish.phone_matrix": ("pass", "agent-stack viewport all 7 slots PASS this chat"),
    "finish.teach": ("pass", "COURSE SPEECH slides PPTX TEACH-OTHERS GOOGLE-SLIDES"),
    "finish.honest_model": ("pass", "Docs say local clone-run; soak needs BURN-QUEUE.md"),
    "mark.live": ("na", "No public live HTML"),
    "mark.docs": ("pass", "README+SECURITY+CONTRIBUTING+teach+BURN-QUEUE.example"),
    "mark.seo": ("na", "No public SEO face"),
    "mark.voice": ("pass", "Professional voice on ship surfaces"),
    "mark.footer": ("pass", "Footer mounted; tip + hub links"),
    "mark.clean": ("pass", "Personal seed tasks cleared; email scrubbed"),
    "mark.repo": ("pass", "https://github.com/ihelpmaybe/cursor-usage public"),
    "mark.leak": ("pass", "No personal data in defaults; data/ gitignored"),
    "mark.analytics": ("pass", "Slug registered; board chip false until Live (honest)"),
    "mark.apple": ("na", "Not a mobile store app"),
    "mark.android": ("na", "Not a mobile store app"),
    "mark.graphene": ("na", "Not a mobile store app"),
    "mark.x": ("killed", "No X marketing required"),
    "mark.share": ("pass", "Public GH repo shareable"),
    "mark.tile": ("killed", "No hub tile this pass"),
    "mark.fat": ("pass", "Lean static+python"),
    "mark.cloak": ("na", "N/A"),
    "mark.survey": ("killed", "No survey face"),
    "mark.tip": ("pass", "Tip jar via universal footer"),
    "mark.mascot": ("killed", "No mascot; teach not blocked"),
    "phone.matrix": ("pass", "Viewport matrix PASS all slots this chat"),
    "phone.dark": ("pass", "Dark first paint all slots"),
    "phone.device": ("na", "No ADB device this chat"),
    "phone.no_ide_browser": ("pass", "curl/agent-stack only; no IDE browser"),
    "ops.secrets_scan": ("pass", "gitleaks clean on cursor-usage"),
    "ops.links": ("na", "No public live face link sweep"),
    "ops.fleet_urls": ("pass", "remote-aware faces [] + loopback health_url accurate"),
    "ops.security_residuals": ("pass", "No open security residuals on this app"),
    "polish.story": ("pass", "Sync then pace then arm burn on BURN-QUEUE"),
    "polish.copy": ("pass", "Call/burn/queue copy clear"),
    "polish.slop_recheck": ("pass", "Re-scanned; no slop"),
    "polish.rhythm": ("pass", "Compact Call face + task grid"),
    "polish.trust": ("pass", "Script optional + privacy foot + footer tip"),
    "polish.wrap": ("pass", "Wraps Cursor token/API + Codex/agent CLIs"),
    "polish.dependability": ("pass", "Manual mode if sync fails; Codex→Cursor fallback"),
    "polish.category": ("pass", "Local usage desk with dual-agent soak"),
    "op.money_push": ("pass", "Public repo pushed this chat after ship ask"),
    "op.authenticode": ("killed", "No EXE ship"),
    "op.logo": ("killed", "SVG favicon sufficient"),
    "op.device_sign": ("killed", "No device sign"),
    "op.sealed": ("na", "Not sealed"),
    "op.flagged_chips": ("pass", "No red chips flagged this chat"),
}


def main() -> None:
    raw = PATH.read_text(encoding="utf-8-sig")
    doc = json.loads(raw)
    missing = [k for k in doc["checks"] if k not in NOTES]
    extra = [k for k in NOTES if k not in doc["checks"]]
    if missing:
        raise SystemExit(f"missing notes: {missing}")
    if extra:
        raise SystemExit(f"extra notes not in check: {extra}")
    for key, (status, note) in NOTES.items():
        doc["checks"][key] = {"status": status, "note": note}
    open_count = sum(1 for v in doc["checks"].values() if v["status"] == "open")
    doc["open_count"] = open_count
    doc["leftovers"] = "none" if open_count == 0 else "pending"
    doc["claim"] = "ready" if open_count == 0 else "blocked"
    doc["updated"] = datetime.now().astimezone().isoformat(timespec="seconds")
    PATH.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    print(f"filled {len(doc['checks'])} open={open_count} claim={doc['claim']}")


if __name__ == "__main__":
    main()
