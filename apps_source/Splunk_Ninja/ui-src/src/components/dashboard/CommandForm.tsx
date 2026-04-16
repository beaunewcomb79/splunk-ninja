import { useState, useRef, useEffect } from 'react'
import { ArrowLeft } from 'lucide-react'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Separator } from '@/components/ui/separator'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { useWorkflowStore } from '@/stores/workflowStore'
import type { CommandMeta } from '@/stores/workflowStore'

// ── Types ────────────────────────────────────────────────────────────────────

interface CommandFormProps {
  command: CommandMeta
  onBack: () => void
  onRun: (commandName: string, args: string) => void
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Command form for entering arguments and running a workflow.
 * Per UI-SPEC Command Form Specification:
 * - Back button (top-left, no background/border, ArrowLeft icon)
 * - Command heading (slug capitalized, 18px semibold)
 * - Description (14px muted)
 * - Separator
 * - Free-text argument input (glass-input, font-mono, Enter submits)
 * - Theme dropdown (only if themeList.length > 0 — per DB-05)
 * - Run Workflow CTA (disabled when args empty)
 *
 * Threat T-07-04: theme names come exclusively from themeList array — user cannot
 * inject arbitrary values via Select (shadcn Select only allows SelectItem children).
 */
export function CommandForm({ command, onBack, onRun }: CommandFormProps) {
  const [args, setArgs] = useState('')
  const [selectedTheme, setSelectedTheme] = useState<string | null>(null)
  const [selectedProject, setSelectedProject] = useState<string | null>(null)
  const [selectedIndex, setSelectedIndex] = useState<string | null>(null)
  const themeList = useWorkflowStore((s) => s.themeList)
  const projectList = useWorkflowStore((s) => s.projectList)
  const indexList = useWorkflowStore((s) => s.indexList)
  const formRef = useRef<HTMLDivElement>(null)

  // Focus management: focus first focusable element on mount (matching QuestionForm pattern)
  useEffect(() => {
    const firstFocusable = formRef.current?.querySelector<HTMLElement>(
      'button, input, select, [tabindex]:not([tabindex="-1"])'
    )
    firstFocusable?.focus()
  }, [])

  function buildFinalArgs(): string {
    let result = args.trim()
    if (selectedProject) {
      result = result ? `${result} --project ${selectedProject}` : `--project ${selectedProject}`
    }
    if (selectedTheme) {
      result = result ? `${result} --theme ${selectedTheme}` : `--theme ${selectedTheme}`
    }
    if (selectedIndex) {
      result = result ? `${result} --index ${selectedIndex}` : `--index ${selectedIndex}`
    }
    return result || args
  }

  function handleRun() {
    const finalArgs = buildFinalArgs()
    onRun(command.name, finalArgs)
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'Enter' && args.trim()) {
      handleRun()
    }
  }

  const isDisabled = args.trim() === ''

  return (
    <div ref={formRef} className="flex flex-col gap-[16px]">
      {/* Back button — top-left, no background/border */}
      <button
        type="button"
        onClick={onBack}
        className="flex items-center gap-[4px] text-[14px] text-muted-foreground hover:text-foreground transition-colors duration-200 focus-visible:ring-1 focus-visible:ring-ring w-fit"
      >
        <ArrowLeft size={16} aria-hidden="true" />
        Back
      </button>

      {/* Command heading */}
      <div className="flex flex-col gap-[4px]">
        <h2 className="text-[18px] font-semibold text-foreground">
          {command.slug.charAt(0).toUpperCase() + command.slug.slice(1)}
        </h2>
        <p className="text-[14px] text-muted-foreground">{command.description}</p>
      </div>

      <Separator />

      {/* Form fields */}
      <div className="flex flex-col gap-[16px]">
        {/* Free-text argument input */}
        <div className="flex flex-col gap-[4px]">
          <Label htmlFor="command-args" className="text-[12px] text-muted-foreground">
            Arguments
          </Label>
          <Input
            id="command-args"
            type="text"
            value={args}
            onChange={(e) => setArgs(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Describe what you want to build..."
            className="glass-input border-border text-foreground font-mono text-[13px] placeholder:text-muted-foreground focus-visible:ring-1 focus-visible:ring-ring"
            aria-describedby="command-args-helper"
          />
          <p id="command-args-helper" className="text-[12px] text-muted-foreground">
            Describe what you want the agent to build.
          </p>
        </div>

        {/* Project name dropdown — only when project names are available (per DB-05) */}
        {projectList.length > 0 && (
          <div className="flex flex-col gap-[4px]">
            <Label htmlFor="command-project" className="text-[12px] text-muted-foreground">
              Project
            </Label>
            <Select
              value={selectedProject ?? ''}
              onValueChange={(val) => setSelectedProject(val || null)}
            >
              <SelectTrigger
                id="command-project"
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

        {/* Theme dropdown — only when themes are available (per DB-05) */}
        {themeList.length > 0 && (
          <div className="flex flex-col gap-[4px]">
            <Label htmlFor="command-theme" className="text-[12px] text-muted-foreground">
              Theme
            </Label>
            <Select
              value={selectedTheme ?? ''}
              onValueChange={(val) => setSelectedTheme(val || null)}
            >
              <SelectTrigger
                id="command-theme"
                className="glass-input border-border text-foreground focus-visible:ring-1 focus-visible:ring-ring"
              >
                <SelectValue placeholder="Select theme..." />
              </SelectTrigger>
              <SelectContent className="glass-panel border-border">
                {themeList.map((t) => (
                  <SelectItem key={t.name} value={t.name}>
                    {t.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        )}

        {/* Index name dropdown — only when index names are available (per DB-05) */}
        {indexList.length > 0 && (
          <div className="flex flex-col gap-[4px]">
            <Label htmlFor="command-index" className="text-[12px] text-muted-foreground">
              Index
            </Label>
            <Select
              value={selectedIndex ?? ''}
              onValueChange={(val) => setSelectedIndex(val || null)}
            >
              <SelectTrigger
                id="command-index"
                className="glass-input border-border text-foreground focus-visible:ring-1 focus-visible:ring-ring"
              >
                <SelectValue placeholder="Select index..." />
              </SelectTrigger>
              <SelectContent className="glass-panel border-border">
                {indexList.map((idx) => (
                  <SelectItem key={idx} value={idx}>
                    {idx}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        )}
      </div>

      {/* Run Workflow CTA */}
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
        Run Workflow
      </Button>
    </div>
  )
}
