import { useEffect, useState } from 'react'
import { Bot } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { useGatewayStore } from '@/stores/gatewayStore'

interface AgentMeta {
  name: string
  description: string
  model: string
  file: string
}

export function AgentList() {
  const { gatewayUrl, authToken, status } = useGatewayStore()
  const [agents, setAgents] = useState<AgentMeta[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!gatewayUrl || status !== 'connected') {
      setLoading(false)
      return
    }

    fetch(`${gatewayUrl}/ui/agents`, {
      headers: { Authorization: `Bearer ${authToken}` },
      signal: AbortSignal.timeout(10000),
    })
      .then((res) => {
        if (!res.ok) return []
        return res.json()
      })
      .then((data: AgentMeta[]) => {
        setAgents(data ?? [])
      })
      .catch(() => {
        setAgents([])
      })
      .finally(() => setLoading(false))
  }, [gatewayUrl, authToken, status])

  if (status !== 'connected') return null
  if (loading) {
    return (
      <Card className="glass-panel border-border">
        <CardHeader>
          <CardTitle className="text-foreground">Agents</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-[14px] text-muted-foreground">Loading agents...</p>
        </CardContent>
      </Card>
    )
  }

  if (agents.length === 0) return null

  return (
    <Card className="glass-panel border-border">
      <CardHeader>
        <CardTitle className="text-foreground">Agents</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="flex flex-col gap-[12px]">
          {agents.map((agent) => (
            <div
              key={agent.name}
              className="flex items-start gap-[12px] py-[8px] border-b border-border last:border-0"
            >
              <Bot className="h-[18px] w-[18px] text-sidebar-primary mt-[2px] shrink-0" />
              <div className="flex-1 min-w-0">
                <p className="text-[14px] font-medium text-foreground truncate">
                  {agent.name}
                </p>
                {agent.description && (
                  <p className="text-[12px] text-muted-foreground mt-[2px]">
                    {agent.description}
                  </p>
                )}
                {agent.model && (
                  <p className="text-[11px] text-[var(--color-step-idle)] mt-[2px] font-mono">
                    {agent.model}
                  </p>
                )}
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}
