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
  { name: 'Viz Tuner', status: 'idle' },
  { name: 'Theme Builder', status: 'idle' },
  { name: 'Validator', status: 'idle' },
  { name: 'Deploy', status: 'idle' },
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
  currentQuestion: QuestionPayload | null
  outputFiles: string[]
  errorMessage: string | null
  deployUrl: string | null

  // Run history
  runHistory: RunHistoryItem[]
  setRunHistory: (items: RunHistoryItem[]) => void

  // Actions
  selectCommand: (cmd: CommandMeta) => void
  clearCommand: () => void
  setArguments: (args: string) => void
  startSession: (sessionId: string) => void
  appendLogLine: (line: string) => void
  updateStep: (stepName: string, status: StepStatus, error?: string) => void
  setQuestion: (q: QuestionPayload | null) => void
  completeSession: (files: string[]) => void
  failSession: (error: string) => void
  cancelSession: () => void
  setDeployUrl: (url: string) => void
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
  currentQuestion: null,
  outputFiles: [],
  errorMessage: null,
  deployUrl: null,

  // Run history
  runHistory: [],
  setRunHistory: (items) => set({ runHistory: items }),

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
      steps: INITIAL_STEPS.map((s) => ({ ...s })),
      logLines: [],
      currentQuestion: null,
      outputFiles: [],
      errorMessage: null,
      deployUrl: null,
    }),

  appendLogLine: (line) =>
    set((state) => {
      const updated = [...state.logLines, line]
      // T-02-13: cap at 5000 lines to prevent unbounded memory growth
      return { logLines: updated.length > 5000 ? updated.slice(-5000) : updated }
    }),

  updateStep: (stepName, status, error) =>
    set((state) => ({
      steps: state.steps.map((s) =>
        s.name === stepName ? { ...s, status, error } : s
      ),
    })),

  setQuestion: (q) =>
    set({ currentQuestion: q, phase: q ? 'paused' : 'running' }),

  completeSession: (files) =>
    set({ outputFiles: files, phase: 'complete', sessionId: null }),

  failSession: (error) =>
    set({ errorMessage: error, phase: 'error', sessionId: null }),

  cancelSession: () => set({ phase: 'idle', sessionId: null }),

  setDeployUrl: (url) => set({ deployUrl: url }),

  reset: () =>
    set({
      phase: 'idle',
      sessionId: null,
      selectedCommand: null,
      argumentInput: '',
      steps: INITIAL_STEPS.map((s) => ({ ...s })),
      logLines: [],
      currentQuestion: null,
      outputFiles: [],
      errorMessage: null,
      deployUrl: null,
    }),
}))
