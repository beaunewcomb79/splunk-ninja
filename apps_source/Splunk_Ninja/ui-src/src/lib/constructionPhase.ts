import type { StepState, WorkflowPhase, ThemeData } from '@/stores/workflowStore'

// ── Construction Phase Type ──────────────────────────────────────────────

export type ConstructionPhase = 'SKELETON' | 'STRUCTURED' | 'THEMED' | 'VALIDATED' | 'COMPLETE'

// ── Phase Visual Parameters ──────────────────────────────────────────────

export const PHASE_STYLES: Record<ConstructionPhase, {
  panelOpacity: number
  shimmer: boolean
  useThemeColors: boolean
  showBadge: boolean
}> = {
  SKELETON:   { panelOpacity: 0.4, shimmer: true,  useThemeColors: false, showBadge: false },
  STRUCTURED: { panelOpacity: 0.7, shimmer: false, useThemeColors: false, showBadge: false },
  THEMED:     { panelOpacity: 0.9, shimmer: false, useThemeColors: true,  showBadge: false },
  VALIDATED:  { panelOpacity: 1.0, shimmer: false, useThemeColors: true,  showBadge: true  },
  COMPLETE:   { panelOpacity: 1.0, shimmer: false, useThemeColors: true,  showBadge: true  },
}

// ── Derivation Functions ─────────────────────────────────────────────────

/**
 * Derive the current construction phase from workflow steps and phase.
 *
 * Pure function -- no side effects, no store mutations. Checks step
 * completion in reverse order to guarantee forward-only phase progression.
 */
export function deriveConstructionPhase(
  steps: StepState[],
  workflowPhase: WorkflowPhase,
): ConstructionPhase {
  if (workflowPhase === 'complete') return 'COMPLETE'

  if (steps.find((s) => s.name === 'Validator')?.status === 'complete') return 'VALIDATED'
  if (steps.find((s) => s.name === 'Theme Builder')?.status === 'complete') return 'THEMED'
  if (steps.find((s) => s.name === 'Builder')?.status === 'complete') return 'STRUCTURED'

  return 'SKELETON'
}

/**
 * Extract the selected theme from the build arguments string.
 *
 * Parses `--theme <name>` from argumentInput and finds the matching
 * theme in the provided list. Returns null if no match or theme not found.
 */
export function extractBuildTheme(
  argumentInput: string,
  themeList: ThemeData[],
): ThemeData | null {
  const match = /--theme\s+(\S+)/.exec(argumentInput)
  if (!match) return null
  return themeList.find((t) => t.name === match[1]) ?? null
}
