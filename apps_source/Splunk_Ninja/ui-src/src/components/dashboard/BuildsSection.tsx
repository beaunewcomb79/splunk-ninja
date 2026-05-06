import { useState, useEffect, useMemo } from 'react'
import { ArrowUpDown, ArrowUp, ArrowDown, ChevronRight, ChevronDown, RefreshCw, Wrench, Hammer, Eye, Rocket, Trash2, Camera, Aperture, GitFork, FileCode, Check } from 'lucide-react'
import { capturePlaywright, captureSelfie } from '@/lib/screenshots'
import { forkBuildDirect, fetchDashboardSource } from '@/lib/splunk'
import { groupBuildsByIdentity, buildIdentityKey, computeDisplayLabels } from '@/lib/versions'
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
import { getBuildRecords, deleteBuildDirect } from '@/lib/splunk'
import { formatCost } from '@/lib/format'
import { BuildDetailPopup } from '@/components/dashboard/BuildDetailPopup'
import { useWorkflowStore } from '@/stores/workflowStore'

// ── Types ────────────────────────────────────────────────────────────────────

interface BuildsSectionProps {
  onAction?: (commandName: string, dashboardPath: string) => void
  onDirectRun?: (commandName: string, args: string) => void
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

export function BuildsSection({ onAction, onDirectRun }: BuildsSectionProps) {
  const buildListVersion = useWorkflowStore((s) => s.buildListVersion)
  const bumpBuildListVersion = useWorkflowStore((s) => s.bumpBuildListVersion)
  const [builds, setBuilds] = useState<BuildRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedBuild, setSelectedBuild] = useState<BuildRecord | null>(null)
  const [popupInitialAction, setPopupInitialAction] = useState<'update' | 'fix' | null>(null)
  const [deletingHash, setDeletingHash] = useState<string | null>(null)
  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(new Set())
  const [shotInFlight, setShotInFlight] = useState<{ hash: string; method: 'playwright' | 'selfie' } | null>(null)
  const [forkingHash, setForkingHash] = useState<string | null>(null)
  const [copied, setCopied] = useState<{ hash: string; kind: 'xml' | 'json' } | null>(null)
  const [copyMenuFor, setCopyMenuFor] = useState<string | null>(null)

  // navigator.clipboard requires a secure context (HTTPS) which Splunk Web
  // often isn't. Fall back to the legacy execCommand('copy') trick via a
  // hidden textarea — works on plain HTTP.
  function copyToClipboard(text: string): boolean {
    try {
      if (navigator.clipboard?.writeText) {
        // Fire-and-forget; promise rejection is treated as a fall-through.
        navigator.clipboard.writeText(text).catch(() => execCopy(text))
        return true
      }
    } catch { /* fall through */ }
    return execCopy(text)
  }

  function execCopy(text: string): boolean {
    const ta = document.createElement('textarea')
    ta.value = text
    ta.setAttribute('readonly', '')
    ta.style.cssText = 'position:fixed; top:0; left:0; opacity:0; pointer-events:none;'
    document.body.appendChild(ta)
    ta.select()
    let ok = false
    try { ok = document.execCommand('copy') } catch { ok = false }
    ta.remove()
    return ok
  }

  async function handleCopySource(build: BuildRecord, kind: 'xml' | 'json') {
    if (!build.hash_id) return
    try {
      const src = await fetchDashboardSource(build)
      const text = kind === 'xml' ? src.xml : src.json
      const ok = copyToClipboard(text)
      if (!ok) throw new Error('clipboard write blocked by browser')
      setCopied({ hash: build.hash_id, kind })
      setTimeout(() => setCopied((c) => (c?.hash === build.hash_id && c.kind === kind ? null : c)), 1200)
    } catch (err) {
      window.alert(`Copy ${kind.toUpperCase()} failed: ${err instanceof Error ? err.message : String(err)}`)
    }
  }

  async function handleFork(build: BuildRecord) {
    if (!build.hash_id) return
    const suggested = `${build.dashboard_name}-fork`
    const newName = window.prompt(
      `Fork "${build.dashboard_name}" to a new dashboard.\n\nThis creates a fresh v1 with a new identity — the original is untouched. ` +
      `The forked dashboard reuses the same theme, project, and deployed XML.\n\nNew name (lowercase, hyphens):`,
      suggested,
    )
    if (!newName || !newName.trim()) return
    setForkingHash(build.hash_id)
    try {
      await forkBuildDirect(build, newName.trim())
      bumpBuildListVersion()
    } catch (err) {
      window.alert(`Fork failed: ${err instanceof Error ? err.message : String(err)}`)
    } finally {
      setForkingHash(null)
    }
  }

  async function runScreenshot(build: BuildRecord, method: 'playwright' | 'selfie') {
    if (!build.hash_id) return
    const splunkApp = build.splunk_app_target || 'Splunk_Ninja'
    const splunkUrl =
      build.splunk_url ||
      `/en-US/app/${splunkApp}/${build.view_name || ''}`
    setShotInFlight({ hash: build.hash_id, method })
    try {
      if (method === 'playwright') {
        await capturePlaywright(build.hash_id, splunkUrl)
      } else {
        await captureSelfie(build.hash_id, splunkUrl)
      }
    } catch (err) {
      window.alert(`${method} screenshot failed: ${err instanceof Error ? err.message : String(err)}`)
    } finally {
      setShotInFlight(null)
    }
  }

  function toggleGroup(key: string) {
    setExpandedGroups((prev) => {
      const next = new Set(prev)
      if (next.has(key)) next.delete(key)
      else next.add(key)
      return next
    })
  }

  // LIFE-09 soft-delete handler. Hash_id is the KV `_key`; React removes
  // Splunk view directly, marks KV with deleted_at (record survives for
  // historical cost/usage stats). `bumpBuildListVersion` triggers the Phase
  // 43 reactive refetch pathway so the row disappears immediately.
  const handleDelete = async (build: BuildRecord) => {
    if (!build.hash_id) return
    const label = build.dashboard_name || build.hash_id
    const ok = window.confirm(
      `Delete "${label}"?\n\nThis removes the Splunk view and marks the record as deleted. ` +
      `The KV Store record (cost, tokens, duration) is kept for historical ` +
      `stats. Rebuilding the same identity restores the row.`,
    )
    if (!ok) return
    setDeletingHash(build.hash_id)
    try {
      const success = await deleteBuildDirect(build.hash_id)
      if (success) {
        bumpBuildListVersion()
      } else {
        window.alert(`Failed to delete "${label}". Check browser console for details.`)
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

  // ── Fetch on mount ──────────────────────────────────────────────────────────
  useEffect(() => {
    setLoading(true)
    getBuildRecords()
      .then((data) => {
        setBuilds(Array.isArray(data) ? data : [])
      })
      .catch(() => {
        setBuilds([])
      })
      .finally(() => {
        setLoading(false)
      })
  }, [buildListVersion])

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
  }, [builds, filterProject, filterTheme, filterDateFrom, filterDateTo, sortKey, sortDir])

  // ── Group filtered+sorted builds by dashboard identity ─────────────────────
  // Each group becomes one parent row (the trunk-tip, highest "vN" on the
  // mainline) plus expandable children for older trunk versions and any
  // branches. Children are sorted newest-first.
  const renderRows = useMemo(() => {
    const groups = groupBuildsByIdentity(filteredBuilds)
    const seen = new Set<string>()
    const ordered: Array<{
      key: string
      latest: BuildRecord
      members: BuildRecord[]
      labels: Map<string, { build: BuildRecord; label: string; isTrunk: boolean; trunkPosition: number }>
    }> = []
    for (const b of filteredBuilds) {
      const k = buildIdentityKey(b)
      if (seen.has(k)) continue
      seen.add(k)
      const members = groups.get(k) ?? [b]
      const labels = computeDisplayLabels(members)
      // Find trunk-tip as the parent row.
      const trunkTip = [...labels.values()]
        .filter((l) => l.isTrunk)
        .sort((a, b2) => b2.trunkPosition - a.trunkPosition)[0]
      const latest = trunkTip?.build ?? members[members.length - 1]!
      // Children = everything except the trunk-tip; newest seq first
      const children = members
        .filter((m) => m !== latest)
        .sort((a, b2) => (b2.build_seq ?? 0) - (a.build_seq ?? 0))
      ordered.push({ key: k, latest, members: [latest, ...children], labels })
    }
    return ordered
  }, [filteredBuilds])

  function labelFor(b: BuildRecord, labels: Map<string, { label: string }>): string {
    if (b.display_label) return b.display_label
    const key = b.hash_id || `${b.dashboard_name}|${b.version}`
    return labels.get(key)?.label || `v${b.version}`
  }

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

      {/* Filter bar */}
      <div className="glass-panel rounded-lg p-[12px] mb-[16px] flex flex-wrap items-end gap-[12px]">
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
          {builds.length === 0
            ? 'No dashboards built yet. Use the Create command to get started.'
            : 'No builds match the current filters.'}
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
              {renderRows.flatMap(({ key, latest, members, labels }) => {
                const hasChildren = members.length > 1
                const expanded = expandedGroups.has(key)
                const children = hasChildren ? members.slice(1) : []
                const renderRow = (build: BuildRecord, isChild: boolean) => (
                <tr
                  key={`${key}::${build.hash_id || build.version}`}
                  className={[
                    'border-b border-white/5 last:border-b-0 transition-colors cursor-pointer',
                    isChild ? 'bg-white/[0.02] hover:bg-white/[0.05]' : 'hover:bg-white/[0.06]',
                  ].join(' ')}
                  onClick={() => { setPopupInitialAction(null); setSelectedBuild(build) }}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { setPopupInitialAction(null); setSelectedBuild(build) } }}
                  aria-label={`View details for ${build.dashboard_name} ${labelFor(build, labels)}`}
                >
                  <td className="px-[12px] py-[10px] text-foreground">
                    <div className="flex items-center gap-[6px]">
                      {/* Chevron column on parent row (only when group has >1) */}
                      {!isChild && hasChildren ? (
                        <button
                          type="button"
                          onClick={(e) => { e.stopPropagation(); toggleGroup(key) }}
                          className="text-muted-foreground hover:text-foreground transition-colors -ml-[4px] p-[2px] rounded"
                          aria-label={expanded ? 'Collapse older versions' : 'Expand older versions'}
                          aria-expanded={expanded}
                        >
                          {expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                        </button>
                      ) : (
                        <span className={isChild ? 'inline-block w-[16px]' : 'inline-block w-[14px]'} aria-hidden="true" />
                      )}
                      {isChild && (
                        <span className="inline-block w-[12px] border-l border-white/15 self-stretch" aria-hidden="true" />
                      )}
                      <span className={isChild ? 'text-muted-foreground' : ''}>
                        {build.dashboard_name}
                      </span>
                    </div>
                  </td>
                  <td className="px-[12px] py-[10px] text-foreground">
                    <Badge variant="secondary">{labelFor(build, labels)}</Badge>
                  </td>
                  <td className="px-[12px] py-[10px] text-foreground">
                    <Badge variant="outline">{build.theme || 'default'}</Badge>
                  </td>
                  <td className="px-[12px] py-[10px] text-foreground">
                    {/* Phase 47 backfill-aware: created_at preferred, timestamp fallback.
                        formatDate returns '—' on empty string, handling null sentinels. */}
                    {formatDate(build.created_at || build.timestamp)}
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
                        { cmd: 'dash:studio:update', icon: RefreshCw, label: 'Update', enabled: true, popupAction: 'update' as const },
                        { cmd: 'dash:studio:fix', icon: Hammer, label: 'Fix', enabled: true, popupAction: 'fix' as const },
                        { cmd: 'dash:studio:optimize', icon: Wrench, label: 'Optimize', enabled: true, popupAction: null },
                        { cmd: 'dash:studio:review', icon: Eye, label: 'Review', enabled: false, popupAction: null },
                        { cmd: 'dash:studio:deploy', icon: Rocket, label: 'Deploy', enabled: false, popupAction: null },
                      ].map(({ cmd, icon: Icon, label, enabled, popupAction }) => (
                        <button
                          key={cmd}
                          type="button"
                          title={enabled ? label : `${label} (coming soon)`}
                          disabled={!enabled}
                          onClick={() => {
                            if (!enabled) return
                            if (popupAction) {
                              setPopupInitialAction(popupAction)
                              setSelectedBuild(build)
                            } else {
                              onAction?.(cmd, build.file_path)
                            }
                          }}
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
                      {/* Fork — only on parent (latest) row, never on children */}
                      {build.hash_id && !isChild && (
                        <button
                          type="button"
                          title="Fork to a new dashboard (clean v1, original untouched)"
                          disabled={forkingHash === build.hash_id}
                          onClick={() => handleFork(build)}
                          className={[
                            'p-[4px] rounded transition-colors',
                            forkingHash === build.hash_id
                              ? 'text-accent animate-pulse'
                              : 'text-muted-foreground hover:text-foreground hover:bg-white/[0.08]',
                          ].join(' ')}
                        >
                          <GitFork size={14} />
                        </button>
                      )}
                      {/* Copy source (single button → JSON / XML popover) */}
                      {build.hash_id && (
                        <div className="relative">
                          <button
                            type="button"
                            title="Copy source"
                            onClick={() => setCopyMenuFor(copyMenuFor === build.hash_id ? null : (build.hash_id ?? null))}
                            className="p-[4px] rounded transition-colors text-muted-foreground hover:text-foreground hover:bg-white/[0.08]"
                          >
                            {copied?.hash === build.hash_id
                              ? <Check size={14} className="text-emerald-400" />
                              : <FileCode size={14} />}
                          </button>
                          {copyMenuFor === build.hash_id && (
                            <>
                              <div
                                className="fixed inset-0 z-30"
                                onClick={() => setCopyMenuFor(null)}
                                aria-hidden="true"
                              />
                              <div className="absolute z-40 top-[calc(100%+2px)] right-0 min-w-[100px] rounded-md border border-border bg-[#0B1520] shadow-lg overflow-hidden">
                                {(['json', 'xml'] as const).map((fmt) => (
                                  <button
                                    key={fmt}
                                    type="button"
                                    onClick={() => { setCopyMenuFor(null); handleCopySource(build, fmt) }}
                                    className="block w-full text-left px-[12px] py-[6px] text-[12px] text-foreground hover:bg-white/[0.08] transition-colors"
                                  >
                                    {fmt.toUpperCase()}
                                  </button>
                                ))}
                              </div>
                            </>
                          )}
                        </div>
                      )}
                      {/* Screenshot buttons — Playwright (server) vs Selfie (browser) */}
                      {build.hash_id && (
                        <>
                          <button
                            type="button"
                            title="Screenshot via Playwright (server-side)"
                            disabled={shotInFlight?.hash === build.hash_id}
                            onClick={() => runScreenshot(build, 'playwright')}
                            className={[
                              'p-[4px] rounded transition-colors',
                              shotInFlight?.hash === build.hash_id && shotInFlight.method === 'playwright'
                                ? 'text-accent animate-pulse'
                                : 'text-muted-foreground hover:text-foreground hover:bg-white/[0.08]',
                            ].join(' ')}
                          >
                            <Camera size={14} />
                          </button>
                          <button
                            type="button"
                            title="Screenshot via browser selfie (html-to-image)"
                            disabled={shotInFlight?.hash === build.hash_id}
                            onClick={() => runScreenshot(build, 'selfie')}
                            className={[
                              'p-[4px] rounded transition-colors',
                              shotInFlight?.hash === build.hash_id && shotInFlight.method === 'selfie'
                                ? 'text-accent animate-pulse'
                                : 'text-muted-foreground hover:text-foreground hover:bg-white/[0.08]',
                            ].join(' ')}
                          >
                            <Aperture size={14} />
                          </button>
                        </>
                      )}
                      {/* LIFE-09 soft-delete — shown when row has a hash_id (ninja-owned). */}
                      {build.hash_id && (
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
                )
                const rows: React.ReactNode[] = [renderRow(latest, false)]
                if (expanded) for (const c of children) rows.push(renderRow(c, true))
                return rows
              })}
            </tbody>
          </table>
        </div>
      )}

      {/* Build detail popup */}
      {selectedBuild && (
        <BuildDetailPopup
          build={selectedBuild}
          builds={builds}
          initialAction={popupInitialAction}
          onRunAction={onDirectRun}
          onClose={() => { setSelectedBuild(null); setPopupInitialAction(null) }}
        />
      )}
    </div>
  )
}
