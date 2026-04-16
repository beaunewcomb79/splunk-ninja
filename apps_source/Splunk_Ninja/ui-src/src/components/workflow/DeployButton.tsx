import { useState } from 'react'
import { Upload, ExternalLink, Loader2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useWorkflowStore } from '@/stores/workflowStore'

type DeployState = 'default' | 'loading' | 'success' | 'error'

interface DeployButtonProps {
  jsonFile: string
}

export function DeployButton({ jsonFile }: DeployButtonProps) {
  const [deployState, setDeployState] = useState<DeployState>('default')
  const [errorMessage, setErrorMessage] = useState<string>('')
  const [deployUrl, setDeployUrlLocal] = useState<string>('')

  const { gatewayUrl, authToken } = useGatewayStore()
  const setDeployUrlInStore = useWorkflowStore((s) => s.setDeployUrl)

  function extractDeployInfo(filePath: string): { app: string; dashboardName: string } {
    // e.g. "projects/Splunk_Ninja/dashboards/foo--bar--v1.json"
    const parts = filePath.replace(/\\/g, '/').split('/')
    // Find "projects" segment (current) or "apps" (legacy KV Store records)
    let prefixIdx = parts.indexOf('projects')
    if (prefixIdx === -1) prefixIdx = parts.indexOf('apps')
    const app = prefixIdx !== -1 && parts[prefixIdx + 1] ? parts[prefixIdx + 1] : 'Splunk_Ninja'
    // Dashboard name = filename without extension
    const filename = parts[parts.length - 1] ?? ''
    const dashboardName = filename.replace(/\.json$/, '')
    return { app, dashboardName }
  }

  async function handleDeploy() {
    setDeployState('loading')
    setErrorMessage('')

    const { app, dashboardName } = extractDeployInfo(jsonFile)

    try {
      const res = await fetch(`${gatewayUrl}/ui/deploy`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
        },
        body: JSON.stringify({
          json_file: jsonFile,
          app,
          dashboard_name: dashboardName,
        }),
      })

      if (!res.ok) {
        const text = await res.text().catch(() => `HTTP ${res.status}`)
        throw new Error(text || `HTTP ${res.status}`)
      }

      const data = await res.json() as { url?: string; dashboard_url?: string }
      const url = data.url ?? data.dashboard_url ?? ''
      setDeployUrlLocal(url)
      setDeployUrlInStore(url)
      setDeployState('success')
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Unknown error'
      setErrorMessage(msg)
      setDeployState('error')
    }
  }

  return (
    <div aria-live="polite">
      {deployState === 'default' && (
        <Button
          type="button"
          onClick={() => { void handleDeploy() }}
          className="bg-primary text-primary-foreground hover:bg-primary/80 text-[14px] font-semibold"
        >
          <Upload className="h-4 w-4 mr-[4px]" />
          Deploy to Splunk
        </Button>
      )}

      {deployState === 'loading' && (
        <Button
          type="button"
          disabled
          className="bg-primary text-primary-foreground text-[14px] font-semibold opacity-50 cursor-not-allowed"
        >
          <Loader2 className="h-4 w-4 mr-[4px] animate-spin" />
          Deploying...
        </Button>
      )}

      {deployState === 'success' && (
        <div className="flex flex-col gap-[8px]">
          <Button
            type="button"
            disabled
            className="bg-[var(--color-status-connected)]/10 border border-[var(--color-status-connected)] text-[var(--color-status-connected)] text-[14px] font-semibold cursor-default"
          >
            <ExternalLink className="h-4 w-4 mr-[4px]" />
            Deployed
          </Button>
          <p className="text-[12px] text-[var(--color-status-connected)]">
            Dashboard deployed.{' '}
            {deployUrl ? (
              <a
                href={deployUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="underline hover:opacity-80"
              >
                Open in Splunk.
              </a>
            ) : (
              'Open in Splunk.'
            )}
          </p>
        </div>
      )}

      {deployState === 'error' && (
        <div className="flex flex-col gap-[8px]">
          <Button
            type="button"
            onClick={() => { void handleDeploy() }}
            className="bg-destructive/10 border border-destructive text-destructive text-[14px] font-semibold hover:bg-destructive/20"
          >
            Deploy failed
          </Button>
          <p className="text-[12px] text-destructive">
            Deploy failed: {errorMessage}. Check the gateway logs.
          </p>
        </div>
      )}
    </div>
  )
}
