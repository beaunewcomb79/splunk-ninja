import { useState } from 'react'
import { ArrowLeft, Lightbulb } from 'lucide-react'
import { Separator } from '@/components/ui/separator'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useStartBlock } from '@/hooks/useReadiness'
import { useRunStore } from '@/stores/runStore'
import { useWorkflowStore } from '@/stores/workflowStore'
import type { CommandMeta } from '@/stores/workflowStore'
import { AppCombobox } from './AppCombobox'
import { ThemePicker } from './ThemePicker'
import { LayoutPicker } from './LayoutPicker'

// ── Types ────────────────────────────────────────────────────────────────────

interface SmartFormProps {
  command: CommandMeta
  onBack: () => void
  onRun: (commandName: string, args: string) => void
  onInterview?: (prompt: string, args: string) => void  // NEW — interview intercept
  // PROJ-02/03/04 — optional; when absent, CreateWizard falls back to
  // useGatewayStore and a no-op refetchContext. DashboardsView always supplies
  // these for dash:studio:create so the AppCombobox POST /ui/projects flow has
  // the gateway URL + token and can refresh the project list after creation.
  gatewayUrl?: string | null
  authToken?: string | null
  refetchContext?: () => Promise<void>
}

interface WizardData {
  selectedProject: string | null
  isNewApp: boolean
  selectedTheme: string | null
  selectedLayout: 'grid' | 'absolute'
  prompt: string
  dashboardName: string   // FORM-01/02: flows through --name CLI flag to the agent
}

// ── Prompt Tips ──────────────────────────────────────────────────────────────

const PROMPT_TIPS = [
  'Describe the scaffolding: "2 tabs, 1 row of single-value KPIs, then 2 charts side-by-side"',
  'Mention specific index names and sourcetypes for accurate SPL',
  'Describe the KPIs or metrics you want to track',
  'Include filtering requirements (host, environment, sourcetype dropdowns)',
  'Specify the time range or update frequency',
]

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Single-page create form for dash:studio:create.
 * All fields visible on one page: App, Theme (carousel), Layout, Prompt.
 * "Create Dashboard" button triggers the AI-guided workflow as an overlay.
 *
 * Replaces the multi-step wizard — all context visible at once for faster iteration.
 */
export function CreateWizard({
  command,
  onBack,
  onRun,
  onInterview,
  gatewayUrl: gatewayUrlProp,
  authToken: authTokenProp,
  refetchContext: refetchContextProp,
}: SmartFormProps) {
  const storeProject = useWorkflowStore((s) => s.selectedProject)
  const projectList = useWorkflowStore((s) => s.projectList)
  const themeList = useWorkflowStore((s) => s.themeList)
  const setSelectedProject = useWorkflowStore((s) => s.setSelectedProject)

  // PROJ-02/04 — fallbacks: when DashboardsView doesn't pass these (shouldn't
  // happen for dash:studio:create, but defensive), read from Zustand. The
  // refetchContext fallback is a no-op so AppCombobox still resolves normally.
  const gatewayStoreUrl = useGatewayStore((s) => s.gatewayUrl)
  const gatewayStoreToken = useGatewayStore((s) => s.authToken)
  const gatewayUrl = gatewayUrlProp ?? gatewayStoreUrl
  const authToken = authTokenProp ?? gatewayStoreToken
  const refetchContext = refetchContextProp ?? (async () => {})

  const [wizardData, setWizardData] = useState<WizardData>({
    selectedProject: storeProject,
    isNewApp: false,
    selectedTheme: null,
    selectedLayout: 'absolute',
    prompt: '',
    dashboardName: '',
  })

  const charCount = wizardData.prompt.length
  const meetsMinimum = charCount >= 20
  const startBlock = useStartBlock()
  const starting = useRunStore((s) => s.starting)
  const canStart = meetsMinimum && startBlock == null && !starting

  function buildFinalArgs(): string {
    let args = wizardData.prompt.trim()
    const trimmedName = wizardData.dashboardName.trim()
    if (trimmedName) args += ` --name ${trimmedName}`                                // FORM-01/02
    if (wizardData.selectedProject) args += ` --project ${wizardData.selectedProject}`
    // FORM-03: ThemePicker emits 'none' string (not null) when user picks No Theme,
    // so this truthy check passes and `--theme none` appears in CLI args — agent
    // reads it as explicit no-theme resolution (see .claude/commands/dash/studio/create.md section 2c).
    if (wizardData.selectedTheme) args += ` --theme ${wizardData.selectedTheme}`
    if (wizardData.selectedLayout === 'absolute') args += ` --layout absolute`
    return args
  }

  function handleCreate() {
    onRun(command.name, buildFinalArgs())
  }

  return (
    <div className="flex flex-col gap-[24px]">
      {/* Back button */}
      <button
        type="button"
        onClick={onBack}
        className="flex items-center gap-[4px] text-[14px] text-muted-foreground hover:text-foreground transition-colors duration-200 w-fit"
      >
        <ArrowLeft size={16} aria-hidden="true" />
        Back
      </button>

      {/* Heading */}
      <div>
        <h2 className="text-[18px] font-semibold text-foreground">Create Dashboard</h2>
        <p className="text-[14px] text-muted-foreground mt-[4px]">
          Configure your dashboard and describe what you want. The AI agents will review your prompt and ask clarifying questions before building.
        </p>
      </div>

      <Separator />

      {/* ── App + Name + Layout row ──────────────────────────────────────── */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-[24px]">
        {/* App selector */}
        <AppCombobox
          apps={projectList}
          value={wizardData.selectedProject}
          onChange={(app, isNew) => {
            setWizardData(prev => ({ ...prev, selectedProject: app, isNewApp: isNew }))
            setSelectedProject(app)
          }}
          gatewayUrl={gatewayUrl}
          authToken={authToken}
          // PROJ-02/04 — after POST /ui/projects 200 returns, refetch
          // /ui/context so the new project appears in the Zustand projectList.
          // AppCombobox then calls onChange(name, true) above, which sets
          // wizardData.selectedProject → the dropdown auto-selects the new
          // project (UI state never leads the filesystem).
          onProjectCreated={async () => {
            await refetchContext()
          }}
        />

        {/* Dashboard name input (FORM-01, FORM-02) */}
        <div className="flex flex-col gap-[12px]">
          <div className="flex flex-col gap-[4px]">
            <label htmlFor="wizard-dashboard-name" className="text-[14px] font-semibold text-foreground">
              Dashboard Name
            </label>
            <p className="text-[12px] text-muted-foreground">
              Kebab-case recommended. Leave blank to derive from prompt.
            </p>
          </div>
          <input
            id="wizard-dashboard-name"
            type="text"
            value={wizardData.dashboardName}
            onChange={(e) => setWizardData(prev => ({ ...prev, dashboardName: e.target.value }))}
            placeholder="my-dashboard-name"
            className="glass-input border border-border rounded-lg px-[12px] py-[8px] text-[14px] text-foreground placeholder:text-muted-foreground outline-none focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/50"
          />
        </div>

        {/* Layout picker */}
        <LayoutPicker
          value={wizardData.selectedLayout}
          onChange={(layout) => setWizardData(prev => ({ ...prev, selectedLayout: layout }))}
        />
      </div>

      {/* ── Theme carousel ───────────────────────────────────────────────── */}
      <ThemePicker
        themes={themeList}
        value={wizardData.selectedTheme}
        onChange={(themeName) => setWizardData(prev => ({ ...prev, selectedTheme: themeName }))}
      />

      <Separator />

      {/* ── Prompt ───────────────────────────────────────────────────────── */}
      <div className="flex flex-col gap-[8px]">
        <Label htmlFor="wizard-prompt" className="text-[14px] font-semibold text-foreground">
          Describe Your Dashboard
        </Label>
        <Textarea
          id="wizard-prompt"
          value={wizardData.prompt}
          onChange={(e) => setWizardData(prev => ({ ...prev, prompt: e.target.value }))}
          placeholder={
            'Example: A KPI dashboard for the web tier showing error rates, average response time, ' +
            'and request volume. Include a host breakdown table with filters for environment and sourcetype.'
          }
          className="glass-input border-border text-foreground text-[13px] placeholder:text-muted-foreground focus-visible:ring-1 focus-visible:ring-ring min-h-[140px] resize-y"
        />
        <p className={[
          'text-[11px] text-right transition-colors',
          meetsMinimum ? 'text-primary' : 'text-muted-foreground',
        ].join(' ')}>
          {charCount} / 20 min
        </p>

        {/* Tips */}
        <div className="glass-panel rounded-md p-[12px]">
          <p className="text-[12px] font-medium text-foreground mb-[6px]">Tips for a great prompt</p>
          <ul className="flex flex-col gap-[4px]">
            {PROMPT_TIPS.map((tip) => (
              <li key={tip} className="flex items-start gap-[6px] text-[12px] text-muted-foreground">
                <Lightbulb size={12} className="shrink-0 mt-[2px] text-muted-foreground" aria-hidden="true" />
                {tip}
              </li>
            ))}
          </ul>
        </div>
      </div>

      <Separator />

      {/* ── Create button — centered focal point ────────────────────────── */}
      <div className="flex flex-col items-center gap-[16px] py-[24px]">
        <button
          type="button"
          onClick={onInterview ? () => onInterview(wizardData.prompt.trim(), buildFinalArgs()) : handleCreate}
          disabled={!canStart}
          className={[
            'px-[72px] py-[20px] text-[22px] font-bold rounded-2xl',
            'bg-primary text-primary-foreground hover:bg-primary/80',
            'transition-all duration-200 disabled:opacity-40 disabled:cursor-not-allowed',
            'focus-visible:ring-2 focus-visible:ring-ring',
          ].join(' ')}
        >
          {starting ? 'Starting...' : 'Create'}
        </button>
        {startBlock && <p className="text-[14px] text-amber-300">{startBlock}</p>}
        {onInterview && (
          <button
            type="button"
            onClick={handleCreate}
            disabled={!canStart}
            className="text-[13px] text-muted-foreground hover:text-foreground underline transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Skip Interview
          </button>
        )}
      </div>
    </div>
  )
}
