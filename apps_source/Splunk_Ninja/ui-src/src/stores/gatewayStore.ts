import { create } from 'zustand'

export type ConnectionStatus = 'connected' | 'connecting' | 'error'

// Pre-load from localStorage synchronously — available before first render
function getInitialConfig(): { url: string; token: string } {
  try {
    const raw = localStorage.getItem('splunk_ninja_gateway')
    if (raw) {
      const parsed = JSON.parse(raw)
      if (parsed?.gateway_url) return { url: parsed.gateway_url, token: parsed.auth_token || '' }
    }
  } catch { /* ignore */ }
  return { url: '', token: '' }
}
const _initial = getInitialConfig()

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
  gatewayUrl: _initial.url,
  authToken: _initial.token,
  hydrated: _initial.url !== '',
  status: _initial.url ? 'connecting' : 'connecting',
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
