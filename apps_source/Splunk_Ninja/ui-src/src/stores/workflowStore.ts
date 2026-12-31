import { create } from 'zustand'

export interface CommandMeta {
  name: string        // "dash:studio:create"
  namespace: string   // "dash:studio"
  slug: string        // "create"
  description: string
}

export interface ThemeData {
  id: string      // file name without .json; what commands take
  name: string    // display name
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

/** Data the forms choose from. The running build is in runStore. */
export interface WorkflowState {
  // Command catalog
  commands: CommandMeta[]
  commandsLoaded: boolean
  setCommands: (cmds: CommandMeta[]) => void

  // Theme data (for the theme pickers)
  themeList: ThemeData[]
  setThemeList: (themes: ThemeData[]) => void

  // Context data (for command form dropdowns)
  projectList: string[]
  setProjectList: (projects: string[]) => void
  indexList: string[]
  setIndexList: (indexes: string[]) => void
  dashboardList: string[]
  setDashboardList: (list: string[]) => void

  // Form selections that persist across command switches
  selectedProject: string | null
  setSelectedProject: (project: string | null) => void
  selectedDashboard: string | null
  setSelectedDashboard: (dashboard: string | null) => void

  // Bumped when the build list changed and must be read again
  buildListVersion: number
  bumpBuildListVersion: () => void
}

export const useWorkflowStore = create<WorkflowState>((set) => ({
  commands: [],
  commandsLoaded: false,
  setCommands: (cmds) => set({ commands: cmds, commandsLoaded: true }),

  themeList: [],
  setThemeList: (themes) => set({ themeList: themes }),

  projectList: [],
  setProjectList: (projects) => set({ projectList: projects }),
  indexList: [],
  setIndexList: (indexes) => set({ indexList: indexes }),
  dashboardList: [],
  setDashboardList: (list) => set({ dashboardList: list }),

  selectedProject: null,
  setSelectedProject: (project) => set({ selectedProject: project }),
  selectedDashboard: null,
  setSelectedDashboard: (dashboard) => set({ selectedDashboard: dashboard }),

  buildListVersion: 0,
  bumpBuildListVersion: () => set((state) => ({ buildListVersion: state.buildListVersion + 1 })),
}))
