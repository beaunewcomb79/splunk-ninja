import { useState } from 'react'
import { ArrowLeft } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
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

interface SmartFormProps {
  command: CommandMeta
  onBack: () => void
  onRun: (commandName: string, args: string) => void
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Smart form for dash:studio:pull.
 * Renders an app dropdown (required) and a dashboard name text input (required).
 * Assembles args as: `${dashboardName} --app ${selectedApp}`.
 *
 * FRM-09: PullForm — app (required), dashboardName (required).
 */
export function PullForm({ command, onBack, onRun }: SmartFormProps) {
  const [selectedApp, setSelectedApp] = useState<string | null>(null)
  const [dashboardName, setDashboardName] = useState('')

  const appList = useWorkflowStore((s) => s.appList)

  function buildFinalArgs(): string {
    return `${dashboardName.trim()} --app ${selectedApp}`
  }

  function handleRun() {
    onRun(command.name, buildFinalArgs())
  }

  const isDisabled = dashboardName.trim() === '' || !selectedApp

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
        {/* App dropdown — required, always rendered (even if empty) */}
        <div className="flex flex-col gap-[4px]">
          <Label htmlFor="pull-app" className="text-[12px] text-muted-foreground">
            App
          </Label>
          <Select
            value={selectedApp ?? ''}
            onValueChange={(val) => setSelectedApp(val || null)}
            disabled={appList.length === 0}
          >
            <SelectTrigger
              id="pull-app"
              className="glass-input border-border text-foreground focus-visible:ring-1 focus-visible:ring-ring"
            >
              <SelectValue placeholder={appList.length === 0 ? 'No apps found' : 'Select app...'} />
            </SelectTrigger>
            <SelectContent className="glass-panel border-border">
              {appList.map((app) => (
                <SelectItem key={app} value={app}>
                  {app}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        {/* Dashboard name input — required */}
        <div className="flex flex-col gap-[4px]">
          <Label htmlFor="pull-dashboard-name" className="text-[12px] text-muted-foreground">
            Dashboard Name
          </Label>
          <Input
            id="pull-dashboard-name"
            type="text"
            value={dashboardName}
            onChange={(e) => setDashboardName(e.target.value)}
            placeholder="my-dashboard-view"
            className="glass-input border-border text-foreground font-mono text-[13px] placeholder:text-muted-foreground focus-visible:ring-1 focus-visible:ring-ring"
          />
          <p className="text-[12px] text-muted-foreground">
            The Splunk view name to pull (not the display title).
          </p>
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
        Pull from Splunk
      </Button>
    </div>
  )
}
