import { useState } from 'react'
import { ArrowLeft } from 'lucide-react'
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
import { DashboardFilePicker } from './DashboardFilePicker'
import { useWorkflowStore } from '@/stores/workflowStore'
import type { CommandMeta } from '@/stores/workflowStore'

// ── Types ────────────────────────────────────────────────────────────────────

interface SmartFormProps {
  command: CommandMeta
  onBack: () => void
  onRun: (commandName: string, args: string) => void
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Smart form for dash:studio:theme.
 * Renders a DashboardFilePicker (required) and an optional theme dropdown
 * with color swatches.
 * Assembles args as: `${selectedFile}` or `${selectedFile} --theme ${selectedTheme}`.
 *
 * FRM-08: ThemeForm — dashboard file (required), theme (optional with color swatches).
 */
export function ThemeForm({ command, onBack, onRun }: SmartFormProps) {
  const [selectedFile, setSelectedFile] = useState<string | null>(null)
  const [selectedTheme, setSelectedTheme] = useState<string | null>(null)

  const themeList = useWorkflowStore((s) => s.themeList)

  function buildFinalArgs(): string {
    let result = selectedFile as string
    if (selectedTheme) result += ` --theme ${selectedTheme}`
    return result
  }

  function handleRun() {
    onRun(command.name, buildFinalArgs())
  }

  const isDisabled = !selectedFile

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

        {/* Theme dropdown — only when themes are available, with color swatches */}
        {themeList.length > 0 && (
          <div className="flex flex-col gap-[4px]">
            <Label htmlFor="theme-select" className="text-[12px] text-muted-foreground">
              Theme
            </Label>
            <Select
              value={selectedTheme ?? ''}
              onValueChange={(val) => setSelectedTheme(val || null)}
            >
              <SelectTrigger
                id="theme-select"
                className="glass-input border-border text-foreground focus-visible:ring-1 focus-visible:ring-ring"
              >
                <SelectValue placeholder="Select theme..." />
              </SelectTrigger>
              <SelectContent className="glass-panel border-border">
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
        Apply Theme
      </Button>
    </div>
  )
}
