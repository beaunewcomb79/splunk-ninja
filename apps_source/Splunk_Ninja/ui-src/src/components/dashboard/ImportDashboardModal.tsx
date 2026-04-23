import { useState, useEffect } from 'react'
import { createPortal } from 'react-dom'
import { X, ChevronRight, ChevronDown, FolderOpen, Folder, FileText, Download } from 'lucide-react'
import { useWorkflowStore } from '@/stores/workflowStore'

// ── Types ────────────────────────────────────────────────────────────────────

interface SplunkApp {
  name: string
  label: string
  dashboard_count: number
}

interface SplunkView {
  name: string
  label: string
}

interface Project {
  name: string
}

interface ImportDashboardModalProps {
  gatewayUrl: string
  authToken: string
  projects: Project[]
  onClose: () => void
}

// ── Component ─────────────────────────────────────────────────────────────────

export function ImportDashboardModal({
  gatewayUrl,
  authToken,
  projects,
  onClose,
}: ImportDashboardModalProps) {
  const bumpBuildListVersion = useWorkflowStore((s) => s.bumpBuildListVersion)

  // Tree state
  const [apps, setApps] = useState<SplunkApp[]>([])
  const [appsLoading, setAppsLoading] = useState(true)
  const [expandedApp, setExpandedApp] = useState<string | null>(null)
  const [viewsByApp, setViewsByApp] = useState<Record<string, SplunkView[]>>({})
  const [viewsLoading, setViewsLoading] = useState<string | null>(null)

  // Selection + destination
  const [selected, setSelected] = useState<{ app: string; view: string; label: string } | null>(null)
  const [targetProject, setTargetProject] = useState<string>(projects[0]?.name ?? '')
  const [importing, setImporting] = useState(false)
  const [importError, setImportError] = useState<string | null>(null)

  // ── Load apps on mount ──
  useEffect(() => {
    setAppsLoading(true)
    fetch(`${gatewayUrl}/ui/apps`, {
      headers: { Authorization: `Bearer ${authToken}` },
      signal: AbortSignal.timeout(15000),
    })
      .then((r) => (r.ok ? r.json() : []))
      .then((data) => setApps(Array.isArray(data) ? data : []))
      .catch(() => setApps([]))
      .finally(() => setAppsLoading(false))
  }, [gatewayUrl, authToken])

  // ── Load views when an app is expanded ──
  const toggleApp = (appName: string) => {
    if (expandedApp === appName) {
      setExpandedApp(null)
      return
    }
    setExpandedApp(appName)
    if (viewsByApp[appName]) return // already loaded

    setViewsLoading(appName)
    fetch(`${gatewayUrl}/ui/apps/${encodeURIComponent(appName)}/views`, {
      headers: { Authorization: `Bearer ${authToken}` },
      signal: AbortSignal.timeout(15000),
    })
      .then((r) => (r.ok ? r.json() : []))
      .then((data) => {
        setViewsByApp((prev) => ({ ...prev, [appName]: Array.isArray(data) ? data : [] }))
      })
      .catch(() => {
        setViewsByApp((prev) => ({ ...prev, [appName]: [] }))
      })
      .finally(() => setViewsLoading(null))
  }

  // ── Import action ──
  const handleImport = async () => {
    if (!selected || !targetProject) return
    setImporting(true)
    setImportError(null)
    try {
      const resp = await fetch(`${gatewayUrl}/ui/import-dashboard`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
        },
        body: JSON.stringify({
          source_app: selected.app,
          view_name: selected.view,
          project: targetProject,
        }),
      })
      if (!resp.ok) {
        const body = await resp.json().catch(() => ({} as Record<string, unknown>))
        const detail = (body as { detail?: { message?: string } }).detail
        const msg = typeof detail === 'string' ? detail : detail?.message ?? `Import failed (HTTP ${resp.status})`
        setImportError(msg)
        return
      }
      bumpBuildListVersion()
      onClose()
    } catch (err) {
      setImportError(err instanceof Error ? err.message : 'Network error — check gateway')
    } finally {
      setImporting(false)
    }
  }

  // ── Portal + backdrop — mirrors BuildDetailPopup / QuestionForm pattern ──
  const mount = document.getElementById('ninja-root') ?? document.body

  return createPortal(
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Import dashboard from Splunk app"
      className="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="relative w-[720px] max-w-[92vw] max-h-[85vh] flex flex-col rounded-[16px] border border-border bg-background shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-[24px] py-[16px] border-b border-border">
          <div>
            <h2 className="text-[16px] font-semibold text-foreground">Import Dashboard from Splunk App</h2>
            <p className="text-[13px] text-muted-foreground mt-[2px]">
              Browse any visible Splunk app, pick a dashboard, and import it into a ninja project.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="p-[4px] rounded text-muted-foreground hover:text-foreground hover:bg-white/[0.06]"
          >
            <X size={18} />
          </button>
        </div>

        {/* Body — split: tree (left) + summary (right) */}
        <div className="flex-1 min-h-0 grid grid-cols-[1fr_280px] gap-[16px] px-[24px] py-[16px] overflow-hidden">
          {/* Tree */}
          <div className="flex flex-col gap-[4px] overflow-y-auto pr-[8px] border-r border-border/60">
            {appsLoading ? (
              <div className="text-[13px] text-muted-foreground py-[16px]">Loading apps…</div>
            ) : apps.length === 0 ? (
              <div className="text-[13px] text-muted-foreground py-[16px]">No apps with dashboards found.</div>
            ) : (
              apps.map((app) => {
                const expanded = expandedApp === app.name
                const views = viewsByApp[app.name] ?? []
                return (
                  <div key={app.name}>
                    <button
                      type="button"
                      onClick={() => toggleApp(app.name)}
                      className="w-full flex items-center gap-[6px] px-[6px] py-[5px] rounded text-left text-[13px] text-foreground hover:bg-white/[0.06] transition-colors"
                    >
                      {expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                      {expanded ? <FolderOpen size={14} className="text-muted-foreground" /> : <Folder size={14} className="text-muted-foreground" />}
                      <span className="flex-1 truncate">{app.label}</span>
                      <span className="text-[11px] text-muted-foreground">({app.dashboard_count})</span>
                    </button>
                    {expanded && (
                      <div className="pl-[24px] flex flex-col gap-[2px] py-[2px]">
                        {viewsLoading === app.name && (
                          <div className="text-[12px] text-muted-foreground px-[6px] py-[4px]">Loading…</div>
                        )}
                        {viewsLoading !== app.name && views.length === 0 && (
                          <div className="text-[12px] text-muted-foreground px-[6px] py-[4px]">No dashboards</div>
                        )}
                        {views.map((v) => {
                          const isSelected =
                            selected?.app === app.name && selected?.view === v.name
                          return (
                            <button
                              key={v.name}
                              type="button"
                              onClick={() =>
                                setSelected({ app: app.name, view: v.name, label: v.label })
                              }
                              className={[
                                'w-full flex items-center gap-[6px] px-[6px] py-[4px] rounded text-left text-[12px] transition-colors',
                                isSelected
                                  ? 'bg-primary/[0.15] text-foreground'
                                  : 'text-muted-foreground hover:bg-white/[0.05] hover:text-foreground',
                              ].join(' ')}
                            >
                              <FileText size={12} />
                              <span className="flex-1 truncate">{v.label}</span>
                            </button>
                          )
                        })}
                      </div>
                    )}
                  </div>
                )
              })
            )}
          </div>

          {/* Summary / destination */}
          <div className="flex flex-col gap-[12px]">
            <div>
              <div className="text-[11px] uppercase tracking-wide text-muted-foreground mb-[4px]">Selected</div>
              {selected ? (
                <div className="rounded border border-border bg-white/[0.03] p-[10px]">
                  <div className="text-[13px] font-medium text-foreground truncate">{selected.label}</div>
                  <div className="text-[11px] text-muted-foreground mt-[2px]">
                    {selected.app} / {selected.view}
                  </div>
                </div>
              ) : (
                <div className="rounded border border-dashed border-border bg-transparent p-[10px] text-[12px] text-muted-foreground">
                  Select a dashboard from the tree
                </div>
              )}
            </div>

            <div>
              <label className="text-[11px] uppercase tracking-wide text-muted-foreground mb-[4px] block">
                Destination project
              </label>
              <select
                value={targetProject}
                onChange={(e) => setTargetProject(e.target.value)}
                className="w-full rounded border border-border bg-white/[0.03] px-[8px] py-[6px] text-[13px] text-foreground focus:outline-none focus:border-primary"
              >
                {projects.length === 0 ? (
                  <option value="">(no projects)</option>
                ) : (
                  projects.map((p) => (
                    <option key={p.name} value={p.name}>{p.name}</option>
                  ))
                )}
              </select>
            </div>

            {importError && (
              <div className="rounded border border-red-500/40 bg-red-500/[0.08] p-[8px] text-[12px] text-red-300">
                {importError}
              </div>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-[8px] px-[24px] py-[14px] border-t border-border">
          <button
            type="button"
            onClick={onClose}
            disabled={importing}
            className="px-[14px] py-[7px] rounded text-[13px] text-muted-foreground hover:text-foreground hover:bg-white/[0.06] transition-colors disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleImport}
            disabled={!selected || !targetProject || importing}
            className={[
              'inline-flex items-center gap-[6px] px-[14px] py-[7px] rounded text-[13px] font-semibold transition-colors',
              !selected || !targetProject || importing
                ? 'bg-white/[0.08] text-muted-foreground/60 cursor-not-allowed'
                : 'bg-primary text-primary-foreground hover:opacity-90',
            ].join(' ')}
          >
            <Download size={14} />
            {importing ? 'Importing…' : 'Import'}
          </button>
        </div>
      </div>
    </div>,
    mount,
  )
}
