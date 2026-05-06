import { useEffect, useState } from 'react'
import { X, ExternalLink, Pencil, Wrench, Rocket, ArrowLeft } from 'lucide-react'
import { motion } from 'framer-motion'
import { NinjaHero } from '@/components/interview/NinjaHero'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import type { BuildRecord } from '@/lib/splunk'
import { parseDashboardPath } from '@/lib/splunk'
import { formatCost } from '@/lib/format'
import { buildIdentityKey, planNextBuild, allocateBuildSeq, isLatestInGroup } from '@/lib/versions'
import { fetchScreenshotBlobUrl, getScreenshotStatus } from '@/lib/screenshots'

// ── Types ─────────────────────────────────────────────────────────────────────

type ActionMode = 'update' | 'fix'

interface BuildDetailPopupProps {
  build: BuildRecord
  builds?: BuildRecord[]
  onClose: () => void
  onRunAction?: (commandName: string, args: string) => void
  initialAction?: ActionMode | null
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function formatDate(iso: string): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (isNaN(d.getTime())) return '—'
  return d.toLocaleDateString('en-US', {
    month: 'long',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function formatDuration(ms?: number): string | null {
  if (ms == null) return null
  const minutes = Math.floor(ms / 60000)
  const seconds = Math.floor((ms % 60000) / 1000).toString().padStart(2, '0')
  return `${minutes}m ${seconds}s`
}

function formatTokens(n?: number): string | null {
  if (n == null) return null
  return n > 999 ? `${(n / 1000).toFixed(1)}K` : String(n)
}

// ── MetaRow ───────────────────────────────────────────────────────────────────

function MetaRow({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-[2px]">
      <span className="text-[11px] font-medium text-muted-foreground uppercase tracking-wider">
        {label}
      </span>
      <div className="text-[13px] text-foreground break-all">{children}</div>
    </div>
  )
}

// ── Component ─────────────────────────────────────────────────────────────────

export function BuildDetailPopup({ build, builds = [], onClose, onRunAction, initialAction = null }: BuildDetailPopupProps) {
  const [actionMode, setActionMode] = useState<ActionMode | null>(initialAction)
  const [prompt, setPrompt] = useState<string>('')
  const [shots, setShots] = useState<{ playwright: string | null; selfie: string | null }>({ playwright: null, selfie: null })

  useEffect(() => {
    let cancelled = false
    async function load() {
      if (!build.hash_id) return
      const status = await getScreenshotStatus(build.hash_id)
      const [pw, sf] = await Promise.all([
        status.playwright ? fetchScreenshotBlobUrl(build.hash_id, 'playwright') : Promise.resolve(null),
        status.selfie ? fetchScreenshotBlobUrl(build.hash_id, 'selfie') : Promise.resolve(null),
      ])
      if (!cancelled) setShots({ playwright: pw, selfie: sf })
    }
    load()
    return () => {
      cancelled = true
      // Revoke blob URLs to prevent memory leak
      setShots((prev) => {
        if (prev.playwright) URL.revokeObjectURL(prev.playwright)
        if (prev.selfie) URL.revokeObjectURL(prev.selfie)
        return prev
      })
    }
  }, [build.hash_id])

  useEffect(() => {
    function handleKey(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', handleKey)
    return () => document.removeEventListener('keydown', handleKey)
  }, [onClose])

  useEffect(() => {
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { document.body.style.overflow = prev }
  }, [])

  const splunkApp = build.splunk_app_target || 'Splunk_Ninja'
  const splunkUrl =
    build.splunk_url ||
    `/en-US/app/${splunkApp}/${build.view_name || parseDashboardPath(build.file_path).viewName}`

  // Group = all builds sharing this dashboard's identity. Drives next-build
  // planning (label + parent_seq + new build_seq) under the lineage-v2 model.
  const group = builds.filter((b) => buildIdentityKey(b) === buildIdentityKey(build))
  const isLatest = isLatestInGroup(build, group)
  const next = planNextBuild(build, group)
  const nextLabel = next.label
  const nextSeq = allocateBuildSeq(group)
  // Display label for this build — prefer the lineage-derived label stored
  // on the record; fall back to the legacy `version` string (prefixed "v")
  // for rows written before the v2 schema.
  const currentLabel = build.display_label || `v${build.version}`

  function openAction(mode: ActionMode) {
    setActionMode(mode)
    setPrompt('')
  }

  function handleGo() {
    if (!actionMode || !onRunAction) return
    const cmd = actionMode === 'update' ? 'dash:studio:update' : 'dash:studio:fix'
    const trimmed = prompt.trim()
    // Lineage-v2 args: pass the seq the agent should write (`--build-seq`),
    // the parent build it descends from (`--parent-seq`), and the display
    // label the UI promised (`--target-label`). The legacy `--target-version`
    // is kept as a fallback for any agent code path still reading it.
    const parentArg = next.parentSeq != null ? ` --parent-seq ${next.parentSeq}` : ''
    const args = `${build.file_path} --project ${build.project} --build-seq ${nextSeq}${parentArg} --target-label ${nextLabel}${trimmed ? ' ' + trimmed : ''}`
    onRunAction(cmd, args)
    onClose()
  }

  const goDisabled = !prompt.trim()

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto"
      role="dialog"
      aria-modal="true"
      aria-label={`Build details: ${build.dashboard_name}`}
    >
      <div
        className="absolute inset-0 bg-black/60"
        onClick={onClose}
        aria-hidden="true"
      />

      <motion.div
        initial={{ opacity: 0, y: 24, scale: 0.97 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.28, ease: 'easeOut' }}
        className="relative z-10 w-full max-w-[600px] mx-[24px] my-[32px] glass-modal rounded-xl overflow-hidden"
      >
        {/* Header */}
        <div className="flex items-center gap-[16px] p-[24px] pb-[16px] border-b border-white/8">
          <NinjaHero size={64} className="flex-shrink-0" />
          <div className="flex flex-col gap-[4px] min-w-0">
            <h2 className="text-[16px] font-semibold text-foreground leading-tight truncate">
              {build.dashboard_name}
            </h2>
            <div className="flex items-center gap-[6px] flex-wrap">
              <Badge variant="secondary">{currentLabel}</Badge>
              {build.theme && <Badge variant="outline">{build.theme}</Badge>}
              {build.project && (
                <span className="text-[12px] text-muted-foreground">{build.project}</span>
              )}
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="ml-auto flex-shrink-0 text-muted-foreground hover:text-foreground transition-colors p-[4px] rounded"
            aria-label="Close popup"
          >
            <X size={18} />
          </button>
        </div>

        {actionMode === null ? (
          <>
            <div className="p-[24px] flex flex-col gap-[16px]">
              {(build.final_prompt || build.prompt_summary) && (
                <MetaRow label="Prompt">
                  <span className="text-muted-foreground whitespace-pre-wrap">
                    {build.final_prompt || build.prompt_summary}
                  </span>
                </MetaRow>
              )}

              <div className="grid grid-cols-2 gap-[16px]">
                <MetaRow label="Version">{currentLabel}</MetaRow>
                <MetaRow label="Theme">{build.theme || <span className="text-muted-foreground">default</span>}</MetaRow>
                {build.project && <MetaRow label="Project">{build.project}</MetaRow>}
                <MetaRow label="Created">{formatDate(build.created_at || build.timestamp)}</MetaRow>
                {build.updated_at && build.updated_at !== (build.created_at || build.timestamp) && (
                  <MetaRow label="Updated">{formatDate(build.updated_at)}</MetaRow>
                )}
                {build.duration_ms != null && (
                  <MetaRow label="Duration">{formatDuration(build.duration_ms)}</MetaRow>
                )}
                {(build.input_tokens != null || build.output_tokens != null) && (
                  <MetaRow label="Tokens">
                    {formatTokens(build.input_tokens) ?? '—'} / {formatTokens(build.output_tokens) ?? '—'}
                  </MetaRow>
                )}
                {build.model && <MetaRow label="Model">{build.model}</MetaRow>}
                {build.cost_usd != null && <MetaRow label="Cost">{formatCost(build.cost_usd)}</MetaRow>}
              </div>

              {build.file_path && (
                <MetaRow label="File path">
                  <span className="font-mono text-[12px] text-muted-foreground">{build.file_path}</span>
                </MetaRow>
              )}

              {(shots.playwright || shots.selfie) && (
                <MetaRow label="Screenshots">
                  <div className="flex flex-wrap gap-[12px] mt-[4px]">
                    {shots.playwright && (
                      <figure className="flex flex-col gap-[4px]">
                        <img
                          src={shots.playwright}
                          alt="Playwright capture"
                          className="rounded border border-white/10 max-w-[280px] max-h-[180px] object-cover object-top"
                        />
                        <figcaption className="text-[11px] text-muted-foreground">Playwright</figcaption>
                      </figure>
                    )}
                    {shots.selfie && (
                      <figure className="flex flex-col gap-[4px]">
                        <img
                          src={shots.selfie}
                          alt="Selfie capture"
                          className="rounded border border-white/10 max-w-[280px] max-h-[180px] object-cover object-top"
                        />
                        <figcaption className="text-[11px] text-muted-foreground">Selfie</figcaption>
                      </figure>
                    )}
                  </div>
                </MetaRow>
              )}

              <MetaRow label="Splunk view">
                <a
                  href={splunkUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-[4px] text-accent hover:underline text-[13px]"
                >
                  {splunkUrl}
                  <ExternalLink size={12} />
                </a>
              </MetaRow>
            </div>

            <div className="px-[24px] pb-[24px] flex flex-wrap gap-[10px]">
              <a
                href={splunkUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-[6px] px-[16px] py-[8px] rounded-md bg-accent text-accent-foreground text-[13px] font-medium hover:opacity-90 transition-opacity"
              >
                <ExternalLink size={14} />
                View dashboard
              </a>

              <button
                type="button"
                onClick={() => openAction('update')}
                disabled={!onRunAction}
                className="inline-flex items-center gap-[6px] px-[16px] py-[8px] rounded-md bg-white/[0.06] text-foreground text-[13px] font-medium hover:bg-white/[0.12] transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <Pencil size={14} />
                Update
              </button>

              <button
                type="button"
                onClick={() => openAction('fix')}
                disabled={!onRunAction}
                className="inline-flex items-center gap-[6px] px-[16px] py-[8px] rounded-md bg-white/[0.06] text-foreground text-[13px] font-medium hover:bg-white/[0.12] transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <Wrench size={14} />
                Fix
              </button>

              <button
                type="button"
                disabled
                title="Coming soon"
                className="inline-flex items-center gap-[6px] px-[16px] py-[8px] rounded-md bg-white/[0.06] text-muted-foreground text-[13px] font-medium cursor-not-allowed opacity-50"
              >
                <Rocket size={14} />
                Publish
              </button>
            </div>
          </>
        ) : (
          /* ─── Action panel: Update / Fix ─────────────────────────────────── */
          <div className="p-[24px] flex flex-col gap-[16px]">
            <button
              type="button"
              onClick={() => setActionMode(null)}
              className="flex items-center gap-[4px] text-[13px] text-muted-foreground hover:text-foreground transition-colors w-fit"
            >
              <ArrowLeft size={14} />
              Back to details
            </button>

            {/* Mode toggle */}
            <div className="flex items-center gap-[8px] p-[4px] rounded-md bg-white/[0.04] w-fit">
              {(['update', 'fix'] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setActionMode(m)}
                  className={[
                    'inline-flex items-center gap-[6px] px-[14px] py-[6px] rounded text-[13px] font-medium transition-colors',
                    actionMode === m
                      ? 'bg-accent text-accent-foreground'
                      : 'text-muted-foreground hover:text-foreground',
                  ].join(' ')}
                >
                  {m === 'update' ? <Pencil size={13} /> : <Wrench size={13} />}
                  {m === 'update' ? 'Update' : 'Fix'}
                </button>
              ))}
            </div>

            {/* Mode explanation */}
            <p className="text-[12px] text-muted-foreground leading-relaxed">
              {actionMode === 'update' ? (
                <><strong className="text-foreground">Update</strong> takes your prompt and just builds — no learning, no blame.</>
              ) : (
                <><strong className="text-foreground">Fix</strong> is treated as a mistake to self-learn from — the agents will record the lesson so the same issue isn't repeated.</>
              )}
            </p>

            {/* Target summary */}
            <div className="rounded-md bg-white/[0.04] px-[12px] py-[10px] text-[12px] text-muted-foreground flex flex-wrap items-center gap-[6px]">
              <span>Working on</span>
              <Badge variant="outline">{build.project}</Badge>
              <span>/</span>
              <Badge variant="secondary">{build.dashboard_name}</Badge>
              <span>·</span>
              <span>{currentLabel} → <span className="text-foreground font-medium">{nextLabel}</span></span>
            </div>

            {/* Prompt */}
            <div className="flex flex-col gap-[4px]">
              <Label htmlFor="action-prompt" className="text-[11px] text-muted-foreground uppercase tracking-wider">
                {actionMode === 'update' ? 'What should change?' : 'What’s wrong?'}
              </Label>
              <Textarea
                id="action-prompt"
                autoFocus
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                placeholder={
                  actionMode === 'update'
                    ? 'Add a host dropdown filter and increase the time range to 24h...'
                    : 'The KPI panels show "Error in where command"...'
                }
                className="glass-input border-border text-foreground text-[13px] placeholder:text-muted-foreground min-h-[96px]"
              />
            </div>

            <p className="text-[11px] text-muted-foreground italic">
              {currentLabel} stays untouched — a new {nextLabel} will be created.
              {!isLatest && (
                <> {' '}This is an older version, so the new build branches as a minor revision.</>
              )}
            </p>

            <div className="flex justify-end">
              <Button
                type="button"
                onClick={handleGo}
                disabled={goDisabled}
                className="bg-primary text-primary-foreground hover:bg-primary/80 text-[14px] font-semibold disabled:opacity-50 disabled:cursor-not-allowed"
              >
                Go
              </Button>
            </div>
          </div>
        )}
      </motion.div>
    </div>
  )
}
