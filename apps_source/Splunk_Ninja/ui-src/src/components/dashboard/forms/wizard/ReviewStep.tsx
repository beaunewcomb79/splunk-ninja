import { useState } from 'react'
import { Pencil, LayoutGrid, LayoutDashboard } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Separator } from '@/components/ui/separator'
import { MiniDashPreview } from '@/components/themes/MiniDashPreview'
import type { ThemeData } from '@/stores/workflowStore'

// ── Types ────────────────────────────────────────────────────────────────────

interface ReviewStepProps {
  wizardData: {
    selectedProject: string | null
    isNewApp: boolean
    selectedTheme: string | null
    selectedLayout: 'grid' | 'absolute'
    prompt: string
  }
  themes: ThemeData[]
  onEdit: (stepId: 'app' | 'theme' | 'layout' | 'prompt') => void
  onBuild: () => void
  buildDisabled: boolean
  onBack: () => void
}

// ── Constants ─────────────────────────────────────────────────────────────────

const PROMPT_TRUNCATE_LENGTH = 200

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Final wizard step — review summary of all selections before building.
 * Shows App, Theme, Layout, and Prompt with edit links back to each step.
 * Theme section renders a MiniDashPreview thumbnail when a theme is selected.
 * Prompt text truncates at 200 chars with expand/collapse toggle.
 *
 * WIZ-12: Review summary card with edit links.
 * WIZ-13: Build Dashboard CTA wired to onBuild (which calls handleNext → onRun).
 */
export function ReviewStep({ wizardData, themes, onEdit, onBuild, buildDisabled, onBack }: ReviewStepProps) {
  const [promptExpanded, setPromptExpanded] = useState(false)

  const matchedTheme = wizardData.selectedTheme
    ? themes.find((t) => t.name === wizardData.selectedTheme) ?? null
    : null

  const promptText = wizardData.prompt
  const isPromptLong = promptText.length > PROMPT_TRUNCATE_LENGTH
  const displayedPrompt =
    isPromptLong && !promptExpanded
      ? promptText.slice(0, PROMPT_TRUNCATE_LENGTH) + '...'
      : promptText

  return (
    <div className="flex flex-col gap-[16px]">
      {/* Summary card */}
      <div className="glass-panel border border-border rounded-lg divide-y divide-border">

        {/* App section */}
        <div className="flex items-start justify-between gap-[12px] p-[16px]">
          <div className="flex flex-col gap-[4px]">
            <span className="text-[12px] font-semibold text-foreground uppercase tracking-wide">Project</span>
            <div className="flex items-center gap-[6px]">
              {wizardData.selectedProject ? (
                <>
                  <span className="text-[14px] text-foreground">{wizardData.selectedProject}</span>
                  {wizardData.isNewApp && (
                    <Badge variant="secondary" className="text-[11px] px-[6px] py-0 h-[18px]">New</Badge>
                  )}
                </>
              ) : (
                <span className="text-[14px] text-muted-foreground">Default</span>
              )}
            </div>
          </div>
          <EditLink onClick={() => onEdit('app')} />
        </div>

        {/* Theme section */}
        <div className="flex items-start justify-between gap-[12px] p-[16px]">
          <div className="flex flex-col gap-[8px]">
            <span className="text-[12px] font-semibold text-foreground uppercase tracking-wide">Theme</span>
            {matchedTheme ? (
              <div className="flex flex-col gap-[6px]">
                <span className="text-[14px] text-foreground">{matchedTheme.name}</span>
                <div className="max-w-[200px] rounded overflow-hidden">
                  <MiniDashPreview theme={matchedTheme} />
                </div>
              </div>
            ) : (
              <span className="text-[14px] text-muted-foreground">None</span>
            )}
          </div>
          <EditLink onClick={() => onEdit('theme')} />
        </div>

        {/* Layout section */}
        <div className="flex items-start justify-between gap-[12px] p-[16px]">
          <div className="flex flex-col gap-[4px]">
            <span className="text-[12px] font-semibold text-foreground uppercase tracking-wide">Layout</span>
            <div className="flex items-center gap-[6px]">
              {wizardData.selectedLayout === 'grid' ? (
                <LayoutGrid size={16} className="text-muted-foreground shrink-0" aria-hidden="true" />
              ) : (
                <LayoutDashboard size={16} className="text-muted-foreground shrink-0" aria-hidden="true" />
              )}
              <span className="text-[14px] text-foreground">
                {wizardData.selectedLayout === 'grid' ? 'Grid' : 'Absolute'}
              </span>
            </div>
          </div>
          <EditLink onClick={() => onEdit('layout')} />
        </div>

        {/* Prompt section */}
        <div className="flex items-start justify-between gap-[12px] p-[16px]">
          <div className="flex flex-col gap-[4px] flex-1 min-w-0">
            <span className="text-[12px] font-semibold text-foreground uppercase tracking-wide">Prompt</span>
            <p className="text-[14px] text-foreground whitespace-pre-wrap break-words">
              {displayedPrompt}
            </p>
            {isPromptLong && (
              <button
                type="button"
                onClick={() => setPromptExpanded((prev) => !prev)}
                className="text-[12px] text-primary hover:underline cursor-pointer w-fit"
              >
                {promptExpanded ? 'Show less' : 'Show more'}
              </button>
            )}
          </div>
          <EditLink onClick={() => onEdit('prompt')} />
        </div>
      </div>

      <Separator />

      {/* Navigation: Back + Build Dashboard */}
      <div className="flex items-center justify-between gap-[8px]">
        <Button
          type="button"
          variant="secondary"
          onClick={onBack}
          className="text-[14px] focus-visible:ring-1 focus-visible:ring-ring"
        >
          Back
        </Button>

        <Button
          type="button"
          onClick={onBuild}
          disabled={buildDisabled}
          className="bg-primary text-primary-foreground hover:bg-primary/80 text-[14px] font-semibold focus-visible:ring-1 focus-visible:ring-ring disabled:opacity-50 disabled:cursor-not-allowed"
        >
          Build Dashboard
        </Button>
      </div>
    </div>
  )
}

// ── EditLink ──────────────────────────────────────────────────────────────────

function EditLink({ onClick }: { onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex items-center gap-[3px] text-[12px] text-primary hover:underline cursor-pointer shrink-0 mt-[2px]"
    >
      <Pencil size={12} aria-hidden="true" />
      Edit
    </button>
  )
}
