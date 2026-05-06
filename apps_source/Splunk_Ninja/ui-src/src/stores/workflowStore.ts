import { create } from 'zustand'

export type StepStatus = 'idle' | 'running' | 'complete' | 'error'
export type WorkflowPhase = 'idle' | 'selecting' | 'argument-input' | 'running' | 'paused' | 'complete' | 'error'

export interface CommandMeta {
  name: string        // "dash:studio:create"
  namespace: string   // "dash:studio"
  slug: string        // "create"
  description: string
}

export interface StepState {
  name: string
  status: StepStatus
  error?: string
  actionText?: string          // Last progress message for this step (drives ChatBubble)
  subagentText?: string        // Latest sub-agent activity text (secondary to actionText)
  runningStartedAt?: number    // Date.now() when step entered 'running' (drives elapsed timer)
}

export interface AgentLogEntry {
  ts: number        // Date.now() when the entry was created
  type: 'progress' | 'tool_use' | 'tool_start' | 'tool_end' | 'detail'
  message: string   // Human-readable text (not raw JSON)
  duration_ms?: number  // Tool execution time in ms (from tool_end events)
}

export interface UsageStats {
  model?: string
  input_tokens?: number
  output_tokens?: number
  cost_usd?: number
  duration_ms?: number
}

export interface ThemeData {
  name: string
  description?: string
  seriesColors: string[]
  status: Record<string, string>
  backgrounds: Record<string, string>
  text: Record<string, string>
  vizDefaults?: Record<string, unknown>
  generation?: {
    prompt?: string
    model?: string
    date?: string
    source?: string
  }
}

export interface QuestionPayload {
  tool_use_id: string
  questions: Array<{
    question: string
    header: string
    multiSelect: boolean
    options: Array<{ label: string; description?: string }>
  }>
}

export interface RunHistoryItem {
  _key?: string
  session_id: string
  command: string
  arguments?: string
  status: 'complete' | 'error' | 'cancelled' | 'running'
  started_at: string
  finished_at?: string
  duration_ms: number | null
  output_files: string[]
  error_message?: string
}

const INITIAL_STEPS: StepState[] = [
  { name: 'Builder', status: 'idle' },
  { name: 'Optimizer', status: 'idle' },
  { name: 'Theme Builder', status: 'idle' },
  { name: 'Validator', status: 'idle' },
]

export interface WorkflowState {
  // Command catalog
  commands: CommandMeta[]
  commandsLoaded: boolean
  setCommands: (cmds: CommandMeta[]) => void

  // Active session
  phase: WorkflowPhase
  sessionId: string | null
  selectedCommand: CommandMeta | null
  argumentInput: string
  steps: StepState[]
  logLines: string[]
  agentLogs: Record<string, AgentLogEntry[]>
  currentQuestion: QuestionPayload | null
  outputFiles: string[]
  errorMessage: string | null
  deployUrl: string | null
  sessionStartedAt: number | null
  buildUsage: UsageStats | null
  finalPrompt: string | null
  buildListVersion: number

  // Completion screenshot popup — set after a successful build/update/fix to
  // trigger a "Dashboard Complete" modal with a freshly-captured selfie.
  completionScreenshot: { hashId: string; splunkUrl: string; dashboardName: string } | null
  setCompletionScreenshot: (s: { hashId: string; splunkUrl: string; dashboardName: string } | null) => void

  // Run history
  runHistory: RunHistoryItem[]
  setRunHistory: (items: RunHistoryItem[]) => void

  // Theme data (for carousel)
  themeList: ThemeData[]
  setThemeList: (themes: ThemeData[]) => void

  // Context data (for command form dropdowns)
  projectList: string[]
  setProjectList: (projects: string[]) => void
  indexList: string[]
  setIndexList: (indexes: string[]) => void
  dashboardList: string[]
  setDashboardList: (list: string[]) => void

  // Sticky form selections — persist across command switches (FRM-22)
  selectedProject: string | null
  setSelectedProject: (project: string | null) => void
  selectedDashboard: string | null
  setSelectedDashboard: (dashboard: string | null) => void

  // Actions
  selectCommand: (cmd: CommandMeta) => void
  clearCommand: () => void
  setArguments: (args: string) => void
  startSession: (sessionId: string) => void
  appendLogLine: (line: string) => void
  appendAgentLog: (stepName: string, entry: AgentLogEntry) => void
  updateStep: (stepName: string, status: StepStatus, error?: string, actionText?: string, subagentText?: string) => void
  setQuestion: (q: QuestionPayload | null) => void
  completeSession: (files: string[], usage?: UsageStats | null, finalPrompt?: string | null, deployUrl?: string | null) => void
  failSession: (error: string) => void
  cancelSession: () => void
  setDeployUrl: (url: string) => void
  bumpBuildListVersion: () => void
  reset: () => void
}

export const useWorkflowStore = create<WorkflowState>((set) => ({
  // Command catalog
  commands: [],
  commandsLoaded: false,
  setCommands: (cmds) => set({ commands: cmds, commandsLoaded: true }),

  // Active session initial state
  phase: 'idle',
  sessionId: null,
  selectedCommand: null,
  argumentInput: '',
  steps: INITIAL_STEPS,
  logLines: [],
  agentLogs: {},
  currentQuestion: null,
  outputFiles: [],
  errorMessage: null,
  deployUrl: null,
  sessionStartedAt: null,
  buildUsage: null,
  finalPrompt: null,
  buildListVersion: 0,
  completionScreenshot: null,
  setCompletionScreenshot: (s) => set({ completionScreenshot: s }),

  // Run history
  runHistory: [],
  setRunHistory: (items) => set({ runHistory: items }),

  // Theme data (for carousel)
  themeList: [],
  setThemeList: (themes) => set({ themeList: themes }),

  // Context data (for command form dropdowns)
  projectList: [],
  setProjectList: (projects) => set({ projectList: projects }),
  indexList: [],
  setIndexList: (indexes) => set({ indexList: indexes }),
  dashboardList: [],
  setDashboardList: (list) => set({ dashboardList: list }),

  // Sticky form selections — persist across command switches (FRM-22)
  selectedProject: null,
  setSelectedProject: (project) => set({ selectedProject: project }),
  selectedDashboard: null,
  setSelectedDashboard: (dashboard) => set({ selectedDashboard: dashboard }),

  // Actions
  selectCommand: (cmd) =>
    set({ selectedCommand: cmd, phase: 'argument-input', argumentInput: '' }),

  clearCommand: () =>
    set({ selectedCommand: null, phase: 'idle', argumentInput: '' }),

  setArguments: (args) => set({ argumentInput: args }),

  startSession: (sessionId) =>
    set({
      sessionId,
      phase: 'running',
      sessionStartedAt: Date.now(),
      steps: INITIAL_STEPS.map((s) => ({ ...s, actionText: undefined, subagentText: undefined, runningStartedAt: undefined })),
      logLines: [],
      agentLogs: {},
      currentQuestion: null,
      outputFiles: [],
      errorMessage: null,
      deployUrl: null,
      buildUsage: null,
      finalPrompt: null,
    }),

  appendLogLine: (line) =>
    set((state) => {
      const updated = [...state.logLines, line]
      // T-02-13: cap at 5000 lines to prevent unbounded memory growth
      return { logLines: updated.length > 5000 ? updated.slice(-5000) : updated }
    }),

  appendAgentLog: (stepName, entry) =>
    set((state) => {
      const existing = state.agentLogs[stepName] ?? []
      const updated = [...existing, entry]
      return {
        agentLogs: {
          ...state.agentLogs,
          [stepName]: updated.length > 500 ? updated.slice(-500) : updated,
        },
      }
    }),

  updateStep: (stepName, status, error, actionText, subagentText) =>
    set((state) => ({
      steps: state.steps.map((s) =>
        s.name === stepName
          ? {
              ...s,
              status,
              error,
              actionText: actionText ?? s.actionText,
              subagentText: subagentText !== undefined
                ? subagentText
                : status !== 'running'
                  ? undefined       // Clear subagentText when step leaves running
                  : s.subagentText,
              runningStartedAt:
                status === 'running' && s.status !== 'running'
                  ? Date.now()
                  : status !== 'running'
                    ? undefined
                    : s.runningStartedAt,
            }
          : s
      ),
    })),

  setQuestion: (q) =>
    set((state) => ({
      currentQuestion: q,
      // Only transition paused → running when clearing a question. If phase
      // has already advanced (complete, error, idle), don't regress it — that
      // caused the pipeline to visually "reset" when the gateway answered back
      // with a complete event before the answer POST returned.
      phase: q ? 'paused' : (state.phase === 'paused' ? 'running' : state.phase),
    })),

  completeSession: (files, usage, finalPrompt, deployUrl) =>
    set((state) => ({
      outputFiles: files,
      buildUsage: usage ?? null,
      finalPrompt: finalPrompt ?? null,
      deployUrl: deployUrl ?? state.deployUrl,
      phase: 'complete',
      sessionId: null,
    })),

  failSession: (error) =>
    set({ errorMessage: error, phase: 'error', sessionId: null }),

  cancelSession: () => set({ phase: 'idle', sessionId: null }),

  setDeployUrl: (url) => set({ deployUrl: url }),

  bumpBuildListVersion: () =>
    set((state) => ({ buildListVersion: state.buildListVersion + 1 })),

  reset: () =>
    set({
      phase: 'idle',
      sessionId: null,
      selectedCommand: null,
      argumentInput: '',
      steps: INITIAL_STEPS.map((s) => ({ ...s, actionText: undefined, subagentText: undefined, runningStartedAt: undefined })),
      logLines: [],
      agentLogs: {},
      currentQuestion: null,
      outputFiles: [],
      errorMessage: null,
      deployUrl: null,
      buildUsage: null,
      finalPrompt: null,
      // buildListVersion intentionally NOT reset — it's a monotonic counter
      selectedProject: null,
      selectedDashboard: null,
    }),
}))
