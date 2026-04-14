import { useState } from 'react'
import { ArrowLeft } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Separator } from '@/components/ui/separator'
import { Textarea } from '@/components/ui/textarea'
import { DashboardFilePicker } from './DashboardFilePicker'
import type { CommandMeta } from '@/stores/workflowStore'

// ── Types ────────────────────────────────────────────────────────────────────

interface SmartFormProps {
  command: CommandMeta
  onBack: () => void
  onRun: (commandName: string, args: string) => void
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Smart form for dash:studio:update.
 * Renders a DashboardFilePicker (required) and a change description textarea (required).
 * Assembles args as: `${selectedFile} ${changeDescription}`.
 *
 * FRM-04: UpdateForm — dashboard file (required), change description (required).
 */
export function UpdateForm({ command, onBack, onRun }: SmartFormProps) {
  const [selectedFile, setSelectedFile] = useState<string | null>(null)
  const [changeDescription, setChangeDescription] = useState('')

  function buildFinalArgs(): string {
    return `${selectedFile} ${changeDescription.trim()}`
  }

  function handleRun() {
    onRun(command.name, buildFinalArgs())
  }

  const isDisabled = !selectedFile || changeDescription.trim() === ''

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
        {/* Dashboard file picker — required */}
        <DashboardFilePicker
          value={selectedFile}
          onChange={setSelectedFile}
          required
        />

        {/* Change description textarea — required */}
        <div className="flex flex-col gap-[4px]">
          <Label htmlFor="update-changes" className="text-[12px] text-muted-foreground">
            Changes
          </Label>
          <Textarea
            id="update-changes"
            value={changeDescription}
            onChange={(e) => setChangeDescription(e.target.value)}
            placeholder="Add a host dropdown filter and increase the time range to 24h..."
            className="glass-input border-border text-foreground text-[13px] placeholder:text-muted-foreground focus-visible:ring-1 focus-visible:ring-ring min-h-[80px]"
          />
        </div>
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
        Apply Updates
      </Button>
    </div>
  )
}
