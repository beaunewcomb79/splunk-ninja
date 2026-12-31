import { create } from 'zustand'
import { getReady } from '@/lib/gateway'
import type { ReadyCheck } from '@/lib/runEvents'

interface ReadinessState {
  /** Null until the gateway has answered once. */
  ready: boolean | null
  checks: Record<string, ReadyCheck>
  /** Ask the gateway now. Keeps the last answer when the gateway does not reply. */
  refresh: () => Promise<void>
  /** Record a refusal that came with the checks behind it (HTTP 503). */
  setNotReady: (checks: Record<string, ReadyCheck>) => void
}

export const useReadinessStore = create<ReadinessState>((set) => ({
  ready: null,
  checks: {},
  refresh: async () => {
    try {
      const { ready, checks } = await getReady()
      set({ ready, checks })
    } catch {
      // A gateway that is down, or that refuses the token, has its own banner.
    }
  },
  setNotReady: (checks) => set({ ready: false, checks }),
}))

/** The checks that stop new builds. */
export function blockingChecks(checks: Record<string, ReadyCheck>): ReadyCheck[] {
  return Object.values(checks).filter((c) => c.required && c.state === 'error')
}
