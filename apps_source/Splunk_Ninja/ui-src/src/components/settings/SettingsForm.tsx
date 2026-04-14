import { useState, useEffect } from 'react'
import { Eye, EyeOff, CheckCircle, XCircle } from 'lucide-react'
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useGatewayStore } from '@/stores/gatewayStore'
import { saveGatewayConfig, getDefaultGatewayUrl } from '@/lib/splunk'

interface Toast {
  id: number
  type: 'success' | 'error'
  message: string
}

let toastIdCounter = 0

export function SettingsForm() {
  const { gatewayUrl, authToken, hydrated, setConfig } = useGatewayStore()
  const defaultUrl = getDefaultGatewayUrl()

  const [urlValue, setUrlValue] = useState(gatewayUrl)
  const [tokenValue, setTokenValue] = useState(authToken)
  const [showToken, setShowToken] = useState(false)
  const [toasts, setToasts] = useState<Toast[]>([])
  const [testingConnection, setTestingConnection] = useState(false)
  const [savingSettings, setSavingSettings] = useState(false)

  // Sync form with store values when they change (e.g., on mount after KV load)
  useEffect(() => {
    if (!hydrated) return  // Wait for KV Store load to finish
    setUrlValue(gatewayUrl || defaultUrl)
    setTokenValue(authToken)
  }, [gatewayUrl, authToken, hydrated, defaultUrl])

  function addToast(type: 'success' | 'error', message: string) {
    const id = ++toastIdCounter
    setToasts((prev) => [...prev, { id, type, message }])
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id))
    }, 3000)
  }

  async function handleTestConnection() {
    if (!urlValue) {
      addToast('error', 'Connection failed: No gateway URL configured.')
      return
    }
    setTestingConnection(true)
    const start = performance.now()
    try {
      const res = await fetch(`${urlValue}/ui/health`, {
        signal: AbortSignal.timeout(5000),
      })
      if (res.ok) {
        const latency = Math.round(performance.now() - start)
        addToast('success', `Connection successful — gateway responded in ${latency}ms.`)
      } else {
        addToast('error', `Connection failed: Gateway returned ${res.status}. Check the gateway URL and token.`)
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Network error'
      addToast('error', `Connection failed: ${message}. Check the gateway URL and token.`)
    } finally {
      setTestingConnection(false)
    }
  }

  async function handleSaveSettings() {
    setSavingSettings(true)
    try {
      await saveGatewayConfig({ gateway_url: urlValue, auth_token: tokenValue })
      setConfig(urlValue, tokenValue)
      addToast('success', 'Settings saved.')
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Unknown error'
      addToast('error', `Failed to save: ${message}`)
    } finally {
      setSavingSettings(false)
    }
  }

  return (
    <div className="relative">
      <Card className="glass-panel border-border">
        <CardHeader>
          <CardTitle className="text-foreground">Gateway Connection</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-col gap-4">
            {/* Gateway URL */}
            <div className="flex flex-col gap-2">
              <Label htmlFor="gateway-url" className="text-foreground text-sm">
                Gateway URL
              </Label>
              <Input
                id="gateway-url"
                type="url"
                value={urlValue}
                onChange={(e) => setUrlValue(e.target.value)}
                placeholder="http://hostname:8443"
                className="font-mono glass-input border-border text-foreground placeholder:text-muted-foreground focus-visible:ring-1 focus-visible:ring-ring"
              />
            </div>

            {/* Auth Token */}
            <div className="flex flex-col gap-2">
              <Label htmlFor="auth-token" className="text-foreground text-sm">
                Auth Token
              </Label>
              <div className="relative">
                <Input
                  id="auth-token"
                  type={showToken ? 'text' : 'password'}
                  value={tokenValue}
                  onChange={(e) => setTokenValue(e.target.value)}
                  placeholder="Bearer token for gateway authentication"
                  className="font-mono glass-input border-border text-foreground placeholder:text-muted-foreground focus-visible:ring-1 focus-visible:ring-ring pr-10"
                />
                <button
                  type="button"
                  aria-label={showToken ? 'Hide token' : 'Show token'}
                  onClick={() => setShowToken((v) => !v)}
                  className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                >
                  {showToken ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            {/* Buttons */}
            <div className="flex gap-3 pt-2">
              <button
                type="button"
                onClick={() => { void handleTestConnection() }}
                disabled={testingConnection}
                className="px-4 py-2 text-sm rounded-md bg-secondary hover:bg-secondary/80 text-foreground transition-colors disabled:opacity-50 disabled:cursor-not-allowed min-h-[36px] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
              >
                {testingConnection ? 'Testing...' : 'Test Connection'}
              </button>
              <button
                type="button"
                onClick={() => { void handleSaveSettings() }}
                disabled={savingSettings}
                className="px-4 py-2 text-sm rounded-md bg-primary hover:bg-primary/80 text-primary-foreground font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed min-h-[36px] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
              >
                {savingSettings ? 'Saving...' : 'Save Settings'}
              </button>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Toast notifications */}
      <div className="fixed bottom-6 right-6 flex flex-col gap-2 z-50">
        {toasts.map((toast) => (
          <div
            key={toast.id}
            className="flex items-center gap-2 px-4 py-3 rounded-md shadow-lg glass-panel border border-border text-foreground text-sm"
          >
            {toast.type === 'success' ? (
              <CheckCircle className="h-4 w-4 text-[var(--color-status-connected)] shrink-0" />
            ) : (
              <XCircle className="h-4 w-4 text-destructive shrink-0" />
            )}
            <span>{toast.message}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
