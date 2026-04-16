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
 * Smart form for dash:studio:deploy.
 * Renders a DashboardFilePicker (required), target project dropdown (required),
 * and a light/dark mode pill toggle.
 * Assembles args as: `${selectedFile} --project ${selectedProject} --${darkLight}`.
 *
 * FRM-05: DeployForm — dashboard file (required), project (required), mode toggle (light/dark).
 */
export function DeployForm({ command, onBack, onRun }: SmartFormProps) {
  const storeProject = useWorkflowStore((s) => s.selectedProject)
  const storeDashboard = useWorkflowStore((s) => s.selectedDashboard)
  const setStoreProject = useWorkflowStore((s) => s.setSelectedProject)
  const setStoreDashboard = useWorkflowStore((s) => s.setSelectedDashboard)
  const projectList = useWorkflowStore((s) => s.projectList)

  const [selectedFile, setSelectedFile] = useState<string | null>(storeDashboard)
  const [selectedProject, setSelectedProject] = useState<string | null>(storeProject)
  const [darkLight, setDarkLight] = useState<'light' | 'dark'>('light')

  function handleFileChange(path: string | null) {
    setSelectedFile(path)
    setStoreDashboard(path)
  }

  function handleProjectChange(val: string | null) {
    setSelectedProject(val || null)
    setStoreProject(val || null)
  }

  function buildFinalArgs(): string {
    return `${selectedFile} --project ${selectedProject} --${darkLight}`
  }

  function handleRun() {
    onRun(command.name, buildFinalArgs())
  }

  const isDisabled = !selectedFile || !selectedProject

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
          onChange={handleFileChange}
          required
        />

        {/* Target project dropdown — required */}
        <div className="flex flex-col gap-[4px]">
          <Label htmlFor="deploy-project" className="text-[12px] text-muted-foreground">
            Target Project
          </Label>
          <Select
            value={selectedProject ?? ''}
            onValueChange={handleProjectChange}
          >
            <SelectTrigger
              id="deploy-project"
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

        {/* Light / Dark mode pill toggle */}
        <div className="flex flex-col gap-[4px]">
          <Label className="text-[12px] text-muted-foreground">Mode</Label>
          <div className="flex gap-[4px]">
            <button
              type="button"
              onClick={() => setDarkLight('light')}
              className={[
                'text-[13px] px-[12px] py-[4px] rounded-md transition-colors duration-150',
                darkLight === 'light'
                  ? 'bg-primary text-primary-foreground'
                  : 'bg-transparent text-muted-foreground border border-border hover:text-foreground',
              ].join(' ')}
            >
              Light
            </button>
            <button
              type="button"
              onClick={() => setDarkLight('dark')}
              className={[
                'text-[13px] px-[12px] py-[4px] rounded-md transition-colors duration-150',
                darkLight === 'dark'
                  ? 'bg-primary text-primary-foreground'
                  : 'bg-transparent text-muted-foreground border border-border hover:text-foreground',
              ].join(' ')}
            >
              Dark
            </button>
          </div>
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
        Deploy to Splunk
      </Button>
    </div>
  )
}
