# Morning Test Checklist — v1.0 + v1.1 Phase 5

**Date:** 2026-04-13
**What was built:** v1.0 milestone (4 phases) + v1.1 Phase 5 (tech debt fixes)

## Prerequisites

1. Start the gateway (if not already running):
   ```bash
   cd /opt/projects/splunk-ninja/agent-gateway
   PYTHONPATH=$(pwd) SPLUNK_HOST=localhost SPLUNK_HEC_TOKEN=$NINJA_HEC_TOKEN python3 -m uvicorn src.main:app --host 0.0.0.0 --port 8443
   ```
2. Build the React app (if assets are stale):
   ```bash
   cd /opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src && npm run build
   ```
3. Hard-refresh browser (Ctrl+Shift+R)

---

## v1.0 Tests (Phases 1-4)

### Phase 1: Foundation
- [ ] Navigate to Splunk Ninja app → React control plane loads, no CSP errors
- [ ] Settings page → enter gateway URL (`http://<ip>:8443`) and token → click Save
- [ ] Health dot turns green when gateway is reachable
- [ ] Sidebar nav: Dashboards, Themes, Logs, Settings all load without full page reload

### Phase 2: Workflow Runner
- [ ] Dashboards page shows command palette with dash:studio commands
- [ ] Select a command → argument input appears → click "Run Workflow"
- [ ] Log terminal shows streaming agent output after ~10-15s startup delay
- [ ] Pipeline steps update as agent progresses (Builder → Optimizer → etc.)
- [ ] If agent asks a question → QuestionForm appears with clickable options
- [ ] Abort button → confirmation dialog → workflow cancels
- [ ] Completed workflow → OutputCard with file paths + Deploy button

### Phase 3: Visual Layer
- [ ] Pipeline DAG: 6 nodes in horizontal row with icons (idle = grey dashed rings)
- [ ] During workflow: nodes animate (idle → running amber pulse → complete green)
- [ ] Info bubbles show action text + elapsed time over running nodes
- [ ] Themes page: 3D carousel with theme cards showing palette swatches + mini dashboard previews
- [ ] Carousel: drag/swipe, arrow keys, pagination dots all work
- [ ] "Select Theme" button only on center card

### Phase 4: Observability
- [ ] Activity nav entry visible in Splunk Ninja app (may need: `curl -sk -u admin:<pass> https://localhost:8089/servicesNS/nobody/Splunk_Ninja/data/ui/nav/_reload -X POST`)
- [ ] Activity dashboard loads with 4 panels (may be empty if no events yet)
- [ ] Logs page in React UI shows summary cards + "Open in Splunk" link
- [ ] After running a workflow: check `sourcetype=ninja:activity` in Splunk search → events should appear with session_id, agent_name, event_type fields

---

## v1.1 Phase 5 Tests (Tech Debt & Settings)

### TD-01: Duration tracking
- [ ] Run a workflow → complete it → check run history in KV Store or React UI → duration_ms should be non-null

### TD-02: Agent list
- [ ] Settings page shows "Connected Agents" section listing agents from /ui/agents

### TD-03: Dead prop removed
- [ ] `grep -r "commandName" apps_source/Splunk_Ninja/ui-src/src/components/workflow/` → should find nothing

### TD-04: CORS env-aware
- [ ] `grep "GATEWAY_CORS_ORIGINS" agent-gateway/src/config.py` → shows alias + validator
- [ ] `grep "GATEWAY_CORS_ORIGINS" agent-gateway/docker-compose.yml` → shows passthrough

### SET-01 + SET-02: Settings persistence
- [ ] Save settings → reload page → settings should persist
- [ ] Settings are keyed to Splunk username (each user gets their own config)

---

## Known Issues / Not Yet Built

- **v1.1 Phase 6-9 not yet executed** — Glass neumorphism redesign, Dashboards page restructure, Themes page restructure, Activity dashboard re-theme
- **Resume:** `/clear` then `/gsd-autonomous --from 6` to continue from Phase 6
- **Gateway must be restarted** after code changes to pick up new Python endpoints
- **npm run build** required after React code changes for Splunk to serve updated assets

---

## Quick Reference

| Component | URL |
|-----------|-----|
| Splunk Ninja App | `http://<ip>:8000/app/Splunk_Ninja/control_plane` |
| Gateway Health | `http://<ip>:8443/ui/health` |
| Gateway Commands | `http://<ip>:8443/ui/commands` |
| Gateway Themes | `http://<ip>:8443/ui/themes` |
| Activity Dashboard | `http://<ip>:8000/app/Splunk_Ninja/ninja-activity--default--v1` |
