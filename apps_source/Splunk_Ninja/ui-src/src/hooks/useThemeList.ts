import { useEffect } from 'react'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useWorkflowStore } from '@/stores/workflowStore'

/**
 * Fetch theme list from gateway /ui/themes endpoint and cache in workflowStore.
 * Call this hook in both ThemesView AND PipelineView/WorkflowRunner so themes
 * are pre-cached before a workflow runs (Pitfall 5 from RESEARCH.md).
 *
 * Only fetches once — skips if themeList is already populated.
 */
export function useThemeList(): void {
  const { gatewayUrl, authToken, status } = useGatewayStore()
  const themeList = useWorkflowStore((s) => s.themeList)
  const setThemeList = useWorkflowStore((s) => s.setThemeList)

  useEffect(() => {
    // Skip if already loaded, gateway not connected, or no URL
    if (themeList.length > 0 || status !== 'connected' || !gatewayUrl) return

    fetch(`${gatewayUrl}/ui/themes`, {
      headers: { Authorization: `Bearer ${authToken}` },
      signal: AbortSignal.timeout(10000),
    })
      .then((res) => {
        if (!res.ok) return
        return res.json()
      })
      .then((data: unknown) => {
        if (Array.isArray(data)) {
          setThemeList(data)
        }
      })
      .catch(() => {
        // Gateway unreachable — carousel shows empty state
      })
  }, [gatewayUrl, authToken, status, themeList.length, setThemeList])
}
