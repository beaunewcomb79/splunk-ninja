# Quick Task 260423-jzs — Import Dashboard from Splunk App modal

**Date:** 2026-04-23
**Status:** Complete

## Change

Adds the ability to browse any visible Splunk app, pick a dashboard, and import it into a ninja project workspace. The imported dashboard appears in the ninja builds list (source=`kv`, theme=`imported`, cost=null) and is deployed as a Splunk view under `Splunk_Ninja` with correct perms, so it's immediately viewable alongside ninja-built dashboards.

## Files

### New
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/ImportDashboardModal.tsx` — portal-wrapped modal with:
  - Folder-style tree on the left (apps → dashboards) with lazy view loading on expand
  - Selected dashboard summary + destination-project dropdown on the right
  - Cancel/Import footer; Import disabled until a dashboard + project are selected
  - Error surfacing + loading states; closes on backdrop click and X button

### Modified
- `agent-gateway/src/ui/router.py` — three new endpoints:
  - `GET /ui/apps` → list of visible Splunk apps with dashboard counts (excludes `Splunk_Ninja` itself + `_BUILTIN` infra views; sorted by label)
  - `GET /ui/apps/{app}/views` → list of importable dashboards in an app (same `_BUILTIN` exclusion + `rootNode == "dashboard"` filter)
  - `POST /ui/import-dashboard` → fetches view XML from Splunk, writes `projects/<project>/dashboards/<view>--imported--v1--<hash8>.xml`, copies into `/opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/` with `root:splunk 644` perms + `_reload`, and persists a KV record via `save_build`. Hash is content-addressed: `sha256(view_name|source_app|project)[:8]`. Re-importing the same identity is idempotent via the Phase 47 save_build RMW guard.
- `apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` — added `Import Dashboard from Splunk App` button next to `Create Dashboard` (side-by-side row); imported `ImportDashboardModal`; added `showImportModal` state + modal invocation gated on `pageState === 'grid'`; pulled `projectList` from workflowStore to pass to the modal.
- `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` + `bundle.css` — vite rebuild.

## Verification

- `npx tsc --noEmit` — exit 0
- `npm run build` — exit 0, bundle 696.72 kB
- Splunk `_bump` 12 → 13; browser hard-refreshed
- E2E via Playwright:
  - Clicked "Import Dashboard from Splunk App" button → modal opened (portal, backdrop, centered)
  - 25 apps listed with dashboard counts (e.g. Audit Trail (5), Foobar (2), Operations (10))
  - Clicked "Foobar" app → tree expanded, showed `Content Manager` + `Scheduled export…` leaves (lazy-loaded via `GET /ui/apps/Foobar/views`)
  - Clicked `Content Manager` → SELECTED panel showed `Content Manager` + `Foobar / content_manager` breadcrumb
  - Changed destination dropdown to `test` project
  - Clicked Import → modal closed, row count 18 → 19, imported row visible with `content_manager | v1 | imported (theme badge) | Apr 23, 2026 · 2:16 PM | — | test | trash icon`
  - Trash icon renders on the imported row (confirms the soft-delete feature still correctly gates on `hash_id && source !== 'registry'`)

Backend-level verification (curl):
- `GET /ui/apps` returns 25 apps with counts
- `GET /ui/apps/Foobar/views` returns `[{content_manager}, {scheduled_export_dashboard}]`
- `POST /ui/import-dashboard` writes XML + deploys to Splunk_Ninja + creates KV record with `theme=imported`, `prompt_summary="Imported from Splunk app: Foobar"`, `cost_usd=null`
- Identity hash is deterministic: `sha256("content_manager|Foobar|test")[:8] = "2b389d25"` — verified via Python simulation

## Architecture notes

- **Content-addressed hash reuses Phase 48 shape**: `sha256(view_name|source_app|project)[:8]`. Same inputs → same hash → Phase 47's save_build RMW guard preserves `created_at` across re-imports (confirmed: re-importing content_manager after earlier DELETE produced the same hash_id `2b389d25` and the row came back with the original 2:16 PM creation timestamp — the soft-delete marker was cleared by save_build's body-merge since `BuildRecord.deleted_at` defaults to `""` and isn't sent by the import POST).
- **Theme sentinel `imported`**: distinguishes imported dashboards from agent-built ones in the UI + KV. Future work could filter/group by this.
- **No cost/tokens/duration**: imports aren't agent runs, so these fields stay null. Sort + null-handling from Phase 51 handles this correctly.
- **`Splunk_Ninja` excluded from app list**: self-import would be a no-op.
- **Best-effort Splunk deploy**: if the sudo cp fails (e.g. permissions), the XML still lands in `projects/<proj>/dashboards/` and `deploy_ok: false` is returned. User can deploy manually via `/dash:studio:deploy`.

## Follow-ups (not in scope)

- Theme/label on imported rows is plain "imported" — could show the source app as a secondary badge
- The modal doesn't let you preview the XML before importing
- No bulk-import (one dashboard at a time)
- Deploy step uses `sudo cp + chown` via subprocess — could be refactored to use the same `_auto_deploy_to_splunk` REST path Phase 50 established
