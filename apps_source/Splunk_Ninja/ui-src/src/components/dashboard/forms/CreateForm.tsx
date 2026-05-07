import { useState } from 'react'
import { ArrowLeft } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Separator } from '@/components/ui/separator'
import { Textarea } from '@/components/ui/textarea'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { useWorkflowStore } from '@/stores/workflowStore'
import type { CommandMeta } from '@/stores/workflowStore'
import { MiniDashPreview } from '@/components/themes/MiniDashPreview'

// ── Types ────────────────────────────────────────────────────────────────────

interface SmartFormProps {
  command: CommandMeta
  onBack: () => void
  onRun: (commandName: string, args: string) => void
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Smart form for dash:studio:create.
 * Renders a prompt textarea, optional project dropdown, and optional theme dropdown
 * with color swatches. Assembles a CLI args string and calls onRun.
 *
 * FRM-03: CreateForm — prompt (required), project (optional), theme (optional).
 */
export function CreateForm({ command, onBack, onRun }: SmartFormProps) {
  const storeProject = useWorkflowStore((s) => s.selectedProject)
  const setStoreProject = useWorkflowStore((s) => s.setSelectedProject)
  const projectList = useWorkflowStore((s) => s.projectList)
  const themeList = useWorkflowStore((s) => s.themeList)

  const [prompt, setPrompt] = useState('')
  const [selectedProject, setSelectedProject] = useState<string | null>(storeProject)
  const [selectedTheme, setSelectedTheme] = useState<string | null>(null)

  function handleProjectChange(val: string | null) {
    setSelectedProject(val || null)
    setStoreProject(val || null)
  }

  function buildFinalArgs(): string {
    let result = prompt.trim()
    if (selectedProject) result += ` --project ${selectedProject}`
    if (selectedTheme) result += ` --theme ${selectedTheme}`
    result += ' --skip-planning'
    return result
  }

  function handleRun() {
    onRun(command.name, buildFinalArgs())
  }

  const isDisabled = prompt.trim() === ''

  return (
    <div className="flex flex-col gap-[16px]">
      {/* Back button */}
      <button
        type="button"
        onClick={onBack}
        className="flex items-center gap-[4px] text-[14px] text-muted-foreground hover:text-foreground transition-colors duration-200 focus-visible:ring-1 focus-visible:ring-ring w-fit"
      >
        <ArrowLeft size={16} aria-hidden="true" />
        Back
      </button>

      {/* Heading + description */}
      <div className="flex flex-col gap-[4px]">
        <h2 className="text-[18px] font-semibold text-foreground">
          {command.slug.charAt(0).toUpperCase() + command.slug.slice(1)}
        </h2>
        <p className="text-[14px] text-muted-foreground">{command.description}</p>
      </div>

      <Separator />

      {/* Form fields */}
      <div className="flex flex-col gap-[16px]">
        {/* Prompt textarea — required */}
        <div className="flex flex-col gap-[4px]">
          <Label htmlFor="create-prompt" className="text-[12px] text-muted-foreground">
            Description
          </Label>
          <div className="relative">
            <Textarea
              id="create-prompt"
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="A KPI dashboard showing error rates and latency for the web tier..."
              className="glass-input border-border text-foreground text-[13px] placeholder:text-muted-foreground focus-visible:ring-1 focus-visible:ring-ring min-h-[100px]"
            />
            {/* Dev-only quick-fill — intentionally subtle so it doesn't
                distract during normal use. Click to drop in a canned test
                prompt. Opacity stays low until hover. */}
            <button
              type="button"
              onClick={() => setPrompt('A simple dashboard showing the count of events in internal using tstats for the past 24hrs')}
              title="Quick-fill test prompt"
              aria-label="Quick-fill test prompt"
              className="absolute bottom-[6px] right-[8px] text-[10px] text-muted-foreground/30 hover:text-muted-foreground transition-colors px-[4px] py-[2px] rounded"
            >
              fill
            </button>
          </div>
        </div>

        {/* Project dropdown — only when projects are available */}
        {projectList.length > 0 && (
          <div className="flex flex-col gap-[4px]">
            <Label htmlFor="create-project" className="text-[12px] text-muted-foreground">
              Project
            </Label>
            <Select
              value={selectedProject ?? ''}
              onValueChange={handleProjectChange}
            >
              <SelectTrigger
                id="create-project"
                className="glass-input border-border text-foreground focus-visible:ring-1 focus-visible:ring-ring"
              >
                <SelectValue placeholder="Select project..." />
              </SelectTrigger>
              <SelectContent className="glass-panel border-border">
                {projectList.map((project) => (
                  <SelectItem key={project} value={project}>
                    {project}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        )}

        {/* Theme dropdown — only when themes are available, with color swatches + None option */}
        {themeList.length > 0 && (
          <div className="flex flex-col gap-[4px]">
            <Label htmlFor="create-theme" className="text-[12px] text-muted-foreground">
              Theme
            </Label>
            <Select
              value={selectedTheme ?? '__none__'}
              onValueChange={(val) => setSelectedTheme(val === '__none__' ? null : val || null)}
            >
              <SelectTrigger
                id="create-theme"
                className="glass-input border-border text-foreground focus-visible:ring-1 focus-visible:ring-ring"
              >
                <SelectValue placeholder="Select theme..." />
              </SelectTrigger>
              <SelectContent className="glass-panel border-border">
                <SelectItem value="__none__">None (no theme)</SelectItem>
                {themeList.map((t) => (
                  <SelectItem key={t.name} value={t.name}>
                    <span className="inline-flex items-center gap-[4px]">
                      {t.name}
                      {[0, 1, 2].map((i) =>
                        t.seriesColors[i] ? (
                          <span
                            key={i}
                            style={{ backgroundColor: t.seriesColors[i] }}
                            className="inline-block w-[12px] h-[12px] rounded-sm flex-shrink-0"
                            aria-hidden="true"
                          />
                        ) : null
                      )}
                    </span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        )}

        {/* MiniDashPreview — shown when a real theme (not None) is selected */}
        {selectedTheme && themeList.length > 0 && (() => {
          const theme = themeList.find((t) => t.name === selectedTheme)
          return theme ? (
            <div className="flex flex-col gap-[4px]">
              <Label className="text-[12px] text-muted-foreground">Preview</Label>
              <MiniDashPreview theme={theme} />
            </div>
          ) : null
        })()}
      </div>

      {/* CTA */}
      <Button
        type="button"
        onClick={handleRun}
        disabled={isDisabled}
        className={[
          'bg-primary text-primary-foreground hover:bg-primary/80',
          'text-[14px] font-semibold',
          'focus-visible:ring-1 focus-visible:ring-ring',
          'disabled:opacity-50 disabled:cursor-not-allowed',
        ].join(' ')}
      >
        Build Dashboard
      </Button>
    </div>
  )
}
