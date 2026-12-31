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
  /** The gateway answers but does not accept the token. /ui/health needs none, so `status` cannot tell. */
  tokenRefused: boolean
  setConfig: (url: string, token: string) => void
  hydrateFromKV: (url: string, token: string) => void
  setStatus: (status: ConnectionStatus, latencyMs?: number, error?: string) => void
  /** Record how the gateway took `token`. An answer about an older token says nothing. */
  noteToken: (token: string, refused: boolean) => void
}

export const useGatewayStore = create<GatewayState>((set) => ({
  gatewayUrl: _initial.url,
  authToken: _initial.token,
  hydrated: _initial.url !== '',
  status: _initial.url ? 'connecting' : 'connecting',
  latencyMs: null,
  lastChecked: null,
  errorMessage: null,
  tokenRefused: false,
  setConfig: (gatewayUrl, authToken) => set({ gatewayUrl, authToken, tokenRefused: false }),
  hydrateFromKV: (gatewayUrl, authToken) => set({ gatewayUrl, authToken, tokenRefused: false, hydrated: true, status: gatewayUrl ? 'connecting' : 'error' }),
  setStatus: (status, latencyMs, errorMessage) =>
    set({
      status,
      latencyMs: latencyMs ?? null,
      lastChecked: new Date(),
      errorMessage: errorMessage ?? null,
    }),
  noteToken: (token, tokenRefused) =>
    set((s) => (s.authToken === token && s.tokenRefused !== tokenRefused ? { tokenRefused } : {})),
}))
