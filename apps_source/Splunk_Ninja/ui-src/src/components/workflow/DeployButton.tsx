import { useState } from 'react'
import { Upload, ExternalLink, Loader2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useWorkflowStore } from '@/stores/workflowStore'

type DeployState = 'default' | 'loading' | 'success' | 'error'

interface DeployButtonProps {
  jsonFile: string
  commandName?: string
}

export function DeployButton({ jsonFile }: DeployButtonProps) {
  const [deployState, setDeployState] = useState<DeployState>('default')
  const [errorMessage, setErrorMessage] = useState<string>('')
  const [deployUrl, setDeployUrlLocal] = useState<string>('')

  const { gatewayUrl, authToken } = useGatewayStore()
  const setDeployUrlInStore = useWorkflowStore((s) => s.setDeployUrl)

  function extractDeployInfo(filePath: string): { app: string; dashboardName: string } {
    // e.g. "apps/Splunk_Ninja/dashboards/foo--bar--v1.json"
    const parts = filePath.replace(/\\/g, '/').split('/')
    // Find "apps" segment and extract app name (segment after "apps")
    const appsIdx = parts.indexOf('apps')
    const app = appsIdx !== -1 && parts[appsIdx + 1] ? parts[appsIdx + 1] : 'Splunk_Ninja'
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
          className="bg-[#62929E] text-[#141A1E] hover:bg-[#85B0BB] text-[14px] font-semibold"
        >
          <Upload className="h-4 w-4 mr-[4px]" />
          Deploy to Splunk
        </Button>
      )}

      {deployState === 'loading' && (
        <Button
          type="button"
          disabled
          className="bg-[#62929E] text-[#141A1E] text-[14px] font-semibold opacity-50 cursor-not-allowed"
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
            className="bg-[#102C1E] border border-[#3DA97C] text-[#3DA97C] text-[14px] font-semibold cursor-default"
          >
            <ExternalLink className="h-4 w-4 mr-[4px]" />
            Deployed
          </Button>
          <p className="text-[12px] text-[#3DA97C]">
            Dashboard deployed.{' '}
            {deployUrl ? (
              <a
                href={deployUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="underline hover:text-[#5AC997]"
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
            className="bg-[#2C1010] border border-[#C0392B] text-[#C0392B] text-[14px] font-semibold hover:bg-[#3A1818]"
          >
            Deploy failed
          </Button>
          <p className="text-[12px] text-[#C0392B]">
            Deploy failed: {errorMessage}. Check the gateway logs.
          </p>
        </div>
      )}
    </div>
  )
}
