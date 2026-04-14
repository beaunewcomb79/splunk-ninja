import { create } from 'zustand'

export type ConnectionStatus = 'connected' | 'connecting' | 'error'

export interface GatewayState {
  gatewayUrl: string
  authToken: string
  hydrated: boolean
  status: ConnectionStatus
  latencyMs: number | null
  lastChecked: Date | null
  errorMessage: string | null
  setConfig: (url: string, token: string) => void
  hydrateFromKV: (url: string, token: string) => void
  setStatus: (status: ConnectionStatus, latencyMs?: number, error?: string) => void
}

export const useGatewayStore = create<GatewayState>((set) => ({
  gatewayUrl: '',
  authToken: '',
  hydrated: false,
  status: 'connecting',
  latencyMs: null,
  lastChecked: null,
  errorMessage: null,
  setConfig: (gatewayUrl, authToken) => set({ gatewayUrl, authToken }),
  hydrateFromKV: (gatewayUrl, authToken) => set({ gatewayUrl, authToken, hydrated: true, status: gatewayUrl ? 'connecting' : 'error' }),
  setStatus: (status, latencyMs, errorMessage) =>
    set({
      status,
      latencyMs: latencyMs ?? null,
      lastChecked: new Date(),
      errorMessage: errorMessage ?? null,
    }),
}))
