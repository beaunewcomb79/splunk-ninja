import { create } from 'zustand'

export type ConnectionStatus = 'connected' | 'connecting' | 'error'

export interface GatewayState {
  gatewayUrl: string
  authToken: string
  status: ConnectionStatus
  latencyMs: number | null
  lastChecked: Date | null
  errorMessage: string | null
  setConfig: (url: string, token: string) => void
  setStatus: (status: ConnectionStatus, latencyMs?: number, error?: string) => void
}

export const useGatewayStore = create<GatewayState>((set) => ({
  gatewayUrl: '',
  authToken: '',
  status: 'connecting',
  latencyMs: null,
  lastChecked: null,
  errorMessage: null,
  setConfig: (gatewayUrl, authToken) => set({ gatewayUrl, authToken }),
  setStatus: (status, latencyMs, errorMessage) =>
    set({
      status,
      latencyMs: latencyMs ?? null,
      lastChecked: new Date(),
      errorMessage: errorMessage ?? null,
    }),
}))
