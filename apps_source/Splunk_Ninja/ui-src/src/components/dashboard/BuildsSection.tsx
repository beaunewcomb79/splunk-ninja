import { useState, useEffect, useMemo } from 'react'
import { ArrowUpDown, ArrowUp, ArrowDown, RefreshCw, Wrench, Hammer, Eye, Rocket, Trash2 } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { Separator } from '@/components/ui/separator'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import type { BuildRecord } from '@/lib/splunk'
import { deleteBuildRecord } from '@/lib/splunk'
import { formatCost } from '@/lib/format'
import { BuildDetailPopup } from '@/components/dashboard/BuildDetailPopup'
import { useWorkflowStore } from '@/stores/workflowStore'

// ── Types ────────────────────────────────────────────────────────────────────

interface BuildsSectionProps {
  gatewayUrl: string
  authToken: string
  onAction?: (commandName: string, dashboardPath: string) => void
}

type SortKey = 'dashboard_name' | 'version' | 'theme' | 'timestamp' | 'cost_usd'
type SortDir = 'asc' | 'desc'

// ── Helpers ───────────────────────────────────────────────────────────────────

function formatDate(iso: string): string {
  if (!iso) return '—'
  // Timestamps are stored as UTC ISO strings (e.g. "2026-04-17T04:58:12Z").
  // Date parses and the formatter renders in the user's local timezone.
  const d = new Date(iso)
  if (isNaN(d.getTime())) return '—'
  const datePart = d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
  const timePart = d.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })
  return `${datePart} · ${timePart}`
}

// ── Component ─────────────────────────────────────────────────────────────────

export function BuildsSection({ gatewayUrl, authToken, onAction }: BuildsSectionProps) {
  const buildListVersion = useWorkflowStore((s) => s.buildListVersion)
  const bumpBuildListVersion = useWorkflowStore((s) => s.bumpBuildListVersion)
  const [builds, setBuilds] = useState<BuildRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedBuild, setSelectedBuild] = useState<BuildRecord | null>(null)
  const [deletingHash, setDeletingHash] = useState<string | null>(null)

  // LIFE-09 soft-delete handler. Hash_id is the KV `_key`; gateway removes
  // Splunk view + project JSON/XML, marks KV with deleted_at (record survives
  // for historical cost/usage stats). `bumpBuildListVersion` triggers the Phase
  // 43 reactive refetch pathway so the row disappears immediately.
  const handleDelete = async (build: BuildRecord) => {
    if (!build.hash_id) return
    const label = build.dashboard_name || build.hash_id
    const ok = window.confirm(
      `Delete "${label}"?\n\nThis removes the Splunk view and source files. ` +
      `The KV Store record (cost, tokens, duration) is kept for historical ` +
      `stats. Rebuilding the same identity restores the row.`,
    )
    if (!ok) return
    setDeletingHash(build.hash_id)
    try {
      const success = await deleteBuildRecord(build.hash_id, gatewayUrl, authToken)
      if (success) {
        bumpBuildListVersion()
      } else {
        window.alert(`Failed to delete "${label}". See gateway logs for details.`)
      }
    } finally {
      setDeletingHash(null)
    }
  }

  // Filter state
  const [filterProject, setFilterProject] = useState('')
  const [filterTheme, setFilterTheme] = useState('')
  const [filterDateFrom, setFilterDateFrom] = useState('')
  const [filterDateTo, setFilterDateTo] = useState('')

  // Sort state
  const [sortKey, setSortKey] = useState<SortKey>('timestamp')
  const [sortDir, setSortDir] = useState<SortDir>('desc')

  // LIFE-03: ninja-built-only filter toggle (default ninja; persists to localStorage).
  // PITFALLS.md §Pitfall 2 — server never drops registry rows; filtering is client-side only.
  const [filter, setFilter] = useState<"ninja" | "all">(() => {
    if (typeof window === 'undefined') return "ninja"
    const stored = window.localStorage.getItem('ninja.builds.filter')
    return stored === 'all' ? 'all' : 'ninja'   // fail-safe to 'ninja' on any unexpected value
  })

  // LIFE-03: first-load banner dismissal (persists to localStorage).
  const [bannerDismissed, setBannerDismissed] = useState<boolean>(() => {
    if (typeof window === 'undefined') return true
    return window.localStorage.getItem('ninja.builds.banner_dismissed') === 'true'
  })

  // Persist filter changes to localStorage
  useEffect(() => {
    if (typeof window !== 'undefined') {
      window.localStorage.setItem('ninja.builds.filter', filter)
    }
  }, [filter])

  // ── Fetch on mount ──────────────────────────────────────────────────────────
  useEffect(() => {
    setLoading(true)
    fetch(`${gatewayUrl}/ui/builds`, {
      headers: { Authorization: `Bearer ${authToken}` },
      signal: AbortSignal.timeout(10000),
    })
      .then((res) => {
        if (!res.ok) return []
        return res.json() as Promise<BuildRecord[]>
      })
      .then((data) => {
        setBuilds(Array.isArray(data) ? data : [])
      })
      .catch(() => {
        setBuilds([])
      })
      .finally(() => {
        setLoading(false)
      })
  }, [gatewayUrl, authToken, buildListVersion])

  // ── Unique theme options derived from actual build data ─────────────────────
  const uniqueThemes = useMemo(
    () => Array.from(new Set(builds.map((b) => b.theme).filter(Boolean))).sort(),
    [builds]
  )

  // ── Sort handler ────────────────────────────────────────────────────────────
  function handleSort(key: SortKey) {
    if (sortKey === key) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))
    } else {
      setSortKey(key)
      setSortDir('asc')
    }
  }

  // ── Sort icon helper ────────────────────────────────────────────────────────
  function SortIcon({ col }: { col: SortKey }) {
    const isActive = sortKey === col
    const iconClass = `ml-[4px] inline-block ${isActive ? 'text-foreground' : 'text-muted-foreground'}`
    if (!isActive) return <ArrowUpDown size={14} className={iconClass} aria-hidden="true" />
    if (sortDir === 'asc') return <ArrowUp size={14} className={iconClass} aria-hidden="true" />
    return <ArrowDown size={14} className={iconClass} aria-hidden="true" />
  }

  // ── Filtered + sorted rows ──────────────────────────────────────────────────
  const filteredBuilds = useMemo(() => {
    let result = builds.slice()

    // LIFE-03: ninja-built filter — hide source === 'registry' rows when filter=ninja.
    // PITFALLS.md §Pitfall 2: NEVER drop registry rows server-side; UI filters client-side only.
    if (filter === "ninja") {
      result = result.filter((b) => b.source !== "registry")
    }

    // Project substring filter (case-insensitive)
    if (filterProject.trim()) {
      const needle = filterProject.trim().toLowerCase()
      result = result.filter((b) => (b.project ?? '').toLowerCase().includes(needle))
    }

    // Theme exact match filter
    if (filterTheme) {
      result = result.filter((b) => b.theme === filterTheme)
    }

    // Date from filter
    if (filterDateFrom) {
      result = result.filter((b) => b.timestamp >= filterDateFrom)
    }

    // Date to filter
    if (filterDateTo) {
      result = result.filter((b) => b.timestamp <= filterDateTo + 'T23:59:59')
    }

    // Sort
    result.sort((a, b) => {
      // 3-way null-aware comparator for cost — PITFALLS.md §Pitfall 6.
      // Nulls ALWAYS last regardless of direction; NEVER use `?? 0` (that
      // visually pretends unknown-cost is free). Direction is computed
      // INTERNALLY here and this branch returns BEFORE the outer flip
      // below — else null rows would jump to the top on descending sort.
      if (sortKey === 'cost_usd') {
        const aNull = a.cost_usd == null
        const bNull = b.cost_usd == null
        if (aNull && bNull) return 0
        if (aNull) return 1    // null always last
        if (bNull) return -1   // null always last
        return sortDir === 'asc'
          ? (a.cost_usd! - b.cost_usd!)
          : (b.cost_usd! - a.cost_usd!)
      }

      let cmp = 0
      if (sortKey === 'version') {
        cmp = parseInt(a.version, 10) - parseInt(b.version, 10)
      } else if (sortKey === 'timestamp') {
        cmp = a.timestamp < b.timestamp ? -1 : a.timestamp > b.timestamp ? 1 : 0
      } else {
        cmp = (a[sortKey] ?? '').localeCompare(b[sortKey] ?? '')
      }
      return sortDir === 'asc' ? cmp : -cmp
    })

    return result
  }, [builds, filter, filterProject, filterTheme, filterDateFrom, filterDateTo, sortKey, sortDir])

  // ── Shared th class ─────────────────────────────────────────────────────────
  const thClass =
    'text-left px-[12px] py-[8px] text-[11px] font-medium text-muted-foreground uppercase tracking-wider cursor-pointer select-none hover:text-foreground transition-colors'

  const thStaticClass =
    'text-left px-[12px] py-[8px] text-[11px] font-medium text-muted-foreground uppercase tracking-wider'

  // ── Render ──────────────────────────────────────────────────────────────────
  return (
    <div>
      <Separator className="my-[8px]" />
      <h2 className="text-[16px] font-semibold text-foreground mb-[16px]">Builds</h2>

      {/* LIFE-03 first-load banner — shown until dismissed and only while filter=ninja */}
      {!bannerDismissed && filter === "ninja" && (
        <div
          className="glass-panel rounded-lg px-[12px] py-[8px] mb-[12px] flex items-center justify-between gap-[12px] border-l-2 border-l-primary"
          role="region"
          aria-label="Filter notice"
        >
          <div className="text-[13px] text-foreground">
            Showing ninja-built dashboards only.{' '}
            <button
              type="button"
              onClick={() => setFilter('all')}
              className="underline underline-offset-2 hover:text-primary transition-colors"
            >
              Show all
            </button>
            {' '}to see every view in Splunk_Ninja.
          </div>
          <button
            type="button"
            onClick={() => {
              setBannerDismissed(true)
              if (typeof window !== 'undefined') {
                window.localStorage.setItem('ninja.builds.banner_dismissed', 'true')
              }
            }}
            aria-label="Dismiss notice"
            className="text-muted-foreground hover:text-foreground transition-colors text-[13px] px-[8px] py-[2px]"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Filter bar */}
      <div className="glass-panel rounded-lg p-[12px] mb-[16px] flex flex-wrap items-end gap-[12px]">
        {/* LIFE-03 source filter toggle — segmented control; first control in the filter bar */}
        <div className="flex flex-col gap-[4px]">
          <label className="text-[11px] text-muted-foreground">View</label>
          <div
            role="radiogroup"
            aria-label="Build source filter"
            className="inline-flex rounded-md border border-border glass-input h-[32px] overflow-hidden"
          >
            <button
              type="button"
              role="radio"
              aria-checked={filter === 'ninja'}
              onClick={() => setFilter('ninja')}
              className={[
                'px-[12px] text-[13px] transition-colors',
                filter === 'ninja'
                  ? 'bg-white/[0.10] text-foreground'
                  : 'text-muted-foreground hover:text-foreground',
              ].join(' ')}
            >
              Ninja built
            </button>
            <button
              type="button"
              role="radio"
              aria-checked={filter === 'all'}
              onClick={() => setFilter('all')}
              className={[
                'px-[12px] text-[13px] transition-colors border-l border-border',
                filter === 'all'
                  ? 'bg-white/[0.10] text-foreground'
                  : 'text-muted-foreground hover:text-foreground',
              ].join(' ')}
            >
              All
            </button>
          </div>
        </div>

        {/* Project text filter */}
        <div className="flex flex-col gap-[4px]">
          <label className="text-[11px] text-muted-foreground">Project</label>
          <Input
            type="text"
            value={filterProject}
            onChange={(e) => setFilterProject(e.target.value)}
            placeholder="Filter by project"
            className="glass-input border-border text-foreground text-[13px] placeholder:text-muted-foreground h-[32px] w-[180px]"
          />
        </div>

        {/* Theme dropdown */}
        <div className="flex flex-col gap-[4px]">
          <label className="text-[11px] text-muted-foreground">Theme</label>
          <Select
            value={filterTheme}
            onValueChange={(val) => setFilterTheme(val === '__all__' ? '' : (val ?? ''))}
          >
            <SelectTrigger className="glass-input border-border text-foreground h-[32px] w-[160px]">
              <SelectValue placeholder="All themes" />
            </SelectTrigger>
            <SelectContent className="glass-panel border-border">
              <SelectItem value="__all__">All themes</SelectItem>
              {uniqueThemes.map((t) => (
                <SelectItem key={t} value={t}>
                  {t}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        {/* Date from */}
        <div className="flex flex-col gap-[4px]">
          <label className="text-[11px] text-muted-foreground">From</label>
          <Input
            type="date"
            value={filterDateFrom}
            onChange={(e) => setFilterDateFrom(e.target.value)}
            className="glass-input border-border text-foreground text-[13px] h-[32px] w-[148px]"
          />
        </div>

        {/* Date to */}
        <div className="flex flex-col gap-[4px]">
          <label className="text-[11px] text-muted-foreground">To</label>
          <Input
            type="date"
            value={filterDateTo}
            onChange={(e) => setFilterDateTo(e.target.value)}
            className="glass-input border-border text-foreground text-[13px] h-[32px] w-[148px]"
          />
        </div>
      </div>

      {/* Table or empty state */}
      {loading ? (
        <p className="text-[13px] text-muted-foreground">Loading builds...</p>
      ) : filteredBuilds.length === 0 ? (
        <p className="text-[14px] text-muted-foreground">
          {builds.length === 0 ? (
            'No dashboards built yet. Use the Create command to get started.'
          ) : filter === 'ninja' ? (
            <>
              No ninja-built dashboards yet. Create one with{' '}
              <code className="px-[4px] py-[1px] rounded bg-white/[0.06] text-[12px]">/dash:studio:create</code>
              {' '}or{' '}
              <button
                type="button"
                onClick={() => setFilter('all')}
                className="underline underline-offset-2 hover:text-primary transition-colors"
              >
                Show all
              </button>
              {' '}to see registry views.
            </>
          ) : (
            'No builds match the current filters.'
          )}
        </p>
      ) : (
        <div className="glass-panel rounded-lg overflow-hidden">
          <table className="w-full text-[13px]">
            <thead>
              <tr className="border-b border-white/8">
                <th
                  className={thClass}
                  onClick={() => handleSort('dashboard_name')}
                >
                  Name <SortIcon col="dashboard_name" />
                </th>
                <th
                  className={thClass}
                  onClick={() => handleSort('version')}
                >
                  Version <SortIcon col="version" />
                </th>
                <th
                  className={thClass}
                  onClick={() => handleSort('theme')}
                >
                  Theme <SortIcon col="theme" />
                </th>
                <th
                  className={thClass}
                  onClick={() => handleSort('timestamp')}
                >
                  Date <SortIcon col="timestamp" />
                </th>
                {/* LIFE-06: sortable Cost column — 3-way null-last comparator, PITFALLS.md §Pitfall 6 */}
                <th
                  className={thClass}
                  onClick={() => handleSort('cost_usd')}
                >
                  Cost <SortIcon col="cost_usd" />
                </th>
                <th className={thStaticClass}>Project</th>
                <th className={thStaticClass}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredBuilds.map((build) => (
                <tr
                  key={build.hash_id}
                  className="border-b border-white/5 last:border-b-0 hover:bg-white/[0.06] transition-colors cursor-pointer"
                  onClick={() => setSelectedBuild(build)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') setSelectedBuild(build) }}
                  aria-label={`View details for ${build.dashboard_name}`}
                >
                  <td className="px-[12px] py-[10px] text-foreground">
                    {build.dashboard_name}
                  </td>
                  <td className="px-[12px] py-[10px] text-foreground">
                    <Badge variant="secondary">v{build.version}</Badge>
                  </td>
                  <td className="px-[12px] py-[10px] text-foreground">
                    <Badge variant="outline">{build.theme || 'default'}</Badge>
                  </td>
                  <td className="px-[12px] py-[10px] text-foreground">
                    {/* LIFE-03 + PITFALLS.md §Pitfall 4: registry rows render '—' (never view.updated).
                        Ninja rows render formatDate(created_at) with timestamp fallback for Phase 47 backfill. */}
                    {build.source === 'registry'
                      ? '—'
                      : formatDate(build.created_at || build.timestamp)}
                  </td>
                  {/* LIFE-06: Cost cell — null sentinel (muted em-dash) distinct from $0.00. PITFALLS.md §Pitfall 6 */}
                  <td className="px-[12px] py-[10px] text-foreground">
                    {build.cost_usd == null ? (
                      <span className="text-muted-foreground" aria-label="no cost data">—</span>
                    ) : (
                      formatCost(build.cost_usd)
                    )}
                  </td>
                  <td className="px-[12px] py-[10px] text-foreground">
                    {build.project || '—'}
                  </td>
                  <td className="px-[12px] py-[10px]">
                    <div className="flex items-center gap-[4px]" onClick={(e) => e.stopPropagation()}>
                      {[
                        { cmd: 'dash:studio:update', icon: RefreshCw, label: 'Update', enabled: true },
                        { cmd: 'dash:studio:fix', icon: Hammer, label: 'Fix', enabled: true },
                        { cmd: 'dash:studio:optimize', icon: Wrench, label: 'Optimize', enabled: true },
                        { cmd: 'dash:studio:review', icon: Eye, label: 'Review', enabled: false },
                        { cmd: 'dash:studio:deploy', icon: Rocket, label: 'Deploy', enabled: false },
                      ].map(({ cmd, icon: Icon, label, enabled }) => (
                        <button
                          key={cmd}
                          type="button"
                          title={enabled ? label : `${label} (coming soon)`}
                          disabled={!enabled}
                          onClick={() => enabled && onAction?.(cmd, build.file_path)}
                          className={[
                            'p-[4px] rounded transition-colors',
                            enabled
                              ? 'text-muted-foreground hover:text-foreground hover:bg-white/[0.08]'
                              : 'text-muted-foreground/30 cursor-not-allowed',
                          ].join(' ')}
                        >
                          <Icon size={14} />
                        </button>
                      ))}
                      {/* LIFE-09 soft-delete — only available on ninja-owned rows
                          that have a hash_id (registry-only rows have none). */}
                      {build.hash_id && build.source !== 'registry' && (
                        <button
                          type="button"
                          title="Delete (removes Splunk view + files; keeps stats)"
                          aria-label={`Delete ${build.dashboard_name}`}
                          disabled={deletingHash === build.hash_id}
                          onClick={() => handleDelete(build)}
                          className={[
                            'p-[4px] rounded transition-colors',
                            deletingHash === build.hash_id
                              ? 'text-muted-foreground/30 cursor-not-allowed'
                              : 'text-muted-foreground hover:text-red-400 hover:bg-red-500/[0.08]',
                          ].join(' ')}
                        >
                          <Trash2 size={14} />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Build detail popup */}
      {selectedBuild && (
        <BuildDetailPopup
          build={selectedBuild}
          onClose={() => setSelectedBuild(null)}
        />
      )}
    </div>
  )
}
