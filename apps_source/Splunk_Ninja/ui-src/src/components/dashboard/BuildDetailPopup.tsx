import { useEffect } from 'react'
import { X, ExternalLink, Pencil, Wrench, Rocket } from 'lucide-react'
import { motion } from 'framer-motion'
import { NinjaHero } from '@/components/interview/NinjaHero'
import { Badge } from '@/components/ui/badge'
import type { BuildRecord } from '@/lib/splunk'
import { parseDashboardPath } from '@/lib/splunk'
import { formatCost } from '@/lib/format'

// ── Types ─────────────────────────────────────────────────────────────────────

interface BuildDetailPopupProps {
  build: BuildRecord
  onClose: () => void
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

export function BuildDetailPopup({ build, onClose }: BuildDetailPopupProps) {
  // Dismiss on Escape key
  useEffect(() => {
    function handleKey(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', handleKey)
    return () => document.removeEventListener('keydown', handleKey)
  }, [onClose])

  // Prevent body scroll while popup is open
  useEffect(() => {
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { document.body.style.overflow = prev }
  }, [])

  // Prefer the server-authoritative splunk_url (gateway already computed the correct
  // /en-US/app/<app>/<view_name> for every row — see agent-gateway/src/ui/router.py).
  // Fall back to view_name, then to file-stem parsing, to handle any legacy row that
  // pre-dates the gateway's splunk_url field.
  const splunkApp = build.splunk_app_target || 'Splunk_Ninja'
  const splunkUrl =
    build.splunk_url ||
    `/en-US/app/${splunkApp}/${build.view_name || parseDashboardPath(build.file_path).viewName}`

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto"
      role="dialog"
      aria-modal="true"
      aria-label={`Build details: ${build.dashboard_name}`}
    >
      {/* Backdrop — click to dismiss */}
      <div
        className="absolute inset-0 bg-black/60"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* Panel */}
      <motion.div
        initial={{ opacity: 0, y: 24, scale: 0.97 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.28, ease: 'easeOut' }}
        className="relative z-10 w-full max-w-[540px] mx-[24px] my-[32px] glass-modal rounded-xl overflow-hidden"
      >
        {/* Header */}
        <div className="flex items-center gap-[16px] p-[24px] pb-[16px] border-b border-white/8">
          <NinjaHero size={64} className="flex-shrink-0" />
          <div className="flex flex-col gap-[4px] min-w-0">
            <h2 className="text-[16px] font-semibold text-foreground leading-tight truncate">
              {build.dashboard_name}
            </h2>
            <div className="flex items-center gap-[6px] flex-wrap">
              <Badge variant="secondary">v{build.version}</Badge>
              {build.theme && <Badge variant="outline">{build.theme}</Badge>}
              {build.project && (
                <span className="text-[12px] text-muted-foreground">{build.project}</span>
              )}
            </div>
          </div>

          {/* Close button */}
          <button
            type="button"
            onClick={onClose}
            className="ml-auto flex-shrink-0 text-muted-foreground hover:text-foreground transition-colors p-[4px] rounded"
            aria-label="Close popup"
          >
            <X size={18} />
          </button>
        </div>

        {/* Metadata grid */}
        <div className="p-[24px] flex flex-col gap-[16px]">
          {(build.final_prompt || build.prompt_summary) && (
            <MetaRow label="Prompt">
              <span className="text-muted-foreground whitespace-pre-wrap">
                {build.final_prompt || build.prompt_summary}
              </span>
            </MetaRow>
          )}

          <div className="grid grid-cols-2 gap-[16px]">
            <MetaRow label="Version">v{build.version}</MetaRow>
            <MetaRow label="Theme">{build.theme || <span className="text-muted-foreground">default</span>}</MetaRow>
            {build.project && <MetaRow label="Project">{build.project}</MetaRow>}
            {/* LIFE-01 / LIFE-02: "Created" is the stable first-seen date (preserved across rebuilds
                by the save_build read-modify-write guard); "Updated" is bumped on every rebuild.
                Falls back to timestamp for legacy rows that predate Phase 47's data-shape work. */}
            <MetaRow label="Created">{formatDate(build.created_at || build.timestamp)}</MetaRow>
            {build.updated_at && build.updated_at !== (build.created_at || build.timestamp) && (
              <MetaRow label="Updated">{formatDate(build.updated_at)}</MetaRow>
            )}

            {/* Build stats (QT-4hx-02) — each row is skipped when its field is missing */}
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

          {/* Splunk link */}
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

        {/* Action buttons */}
        <div className="px-[24px] pb-[24px] flex flex-wrap gap-[10px]">
          {/* View — active */}
          <a
            href={splunkUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-[6px] px-[16px] py-[8px] rounded-md bg-accent text-accent-foreground text-[13px] font-medium hover:opacity-90 transition-opacity"
          >
            <ExternalLink size={14} />
            View dashboard
          </a>

          {/* Update — grayed, disabled */}
          <button
            type="button"
            disabled
            title="Coming soon"
            className="inline-flex items-center gap-[6px] px-[16px] py-[8px] rounded-md bg-white/[0.06] text-muted-foreground text-[13px] font-medium cursor-not-allowed opacity-50"
          >
            <Pencil size={14} />
            Update
          </button>

          {/* Fix — grayed, disabled */}
          <button
            type="button"
            disabled
            title="Coming soon"
            className="inline-flex items-center gap-[6px] px-[16px] py-[8px] rounded-md bg-white/[0.06] text-muted-foreground text-[13px] font-medium cursor-not-allowed opacity-50"
          >
            <Wrench size={14} />
            Fix
          </button>

          {/* Publish — grayed, disabled */}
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
      </motion.div>
    </div>
  )
}
