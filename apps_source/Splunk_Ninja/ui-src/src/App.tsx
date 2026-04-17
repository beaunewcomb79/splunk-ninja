import { Routes, Route, Navigate } from 'react-router-dom'
import { useEffect } from 'react'
import { AppShell } from '@/components/layout/AppShell'
import { OverviewView } from '@/views/OverviewView'
import { DashboardsView } from '@/views/DashboardsView'
import { ThemesView } from '@/views/ThemesView'
import { LogsView } from '@/views/LogsView'
import { UsageView } from '@/views/UsageView'
import { SettingsView } from '@/views/SettingsView'
import { useGatewayHealth } from '@/hooks/useGatewayHealth'
import { useGatewayStore } from '@/stores/gatewayStore'
import { getGatewayConfig } from '@/lib/splunk'

function App() {
  const hydrateFromKV = useGatewayStore((s) => s.hydrateFromKV)
  const setConfig = useGatewayStore((s) => s.setConfig)

  // Load saved config from KV Store on mount and auto-connect
  useEffect(() => {
    getGatewayConfig().then((config) => {
      if (config?.gateway_url) {
        hydrateFromKV(config.gateway_url, config.auth_token || '')
        // Trigger health check immediately — same as Save button
        setConfig(config.gateway_url, config.auth_token || '')
      } else {
        hydrateFromKV('', '')
      }
    }).catch(() => {
      hydrateFromKV('', '')
    })
  }, [hydrateFromKV, setConfig])

  // Start health polling
  useGatewayHealth()

  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/overview" element={<OverviewView />} />
        <Route path="/dashboards" element={<DashboardsView />} />
        <Route path="/themes" element={<ThemesView />} />
        <Route path="/logs" element={<LogsView />} />
        <Route path="/usage" element={<UsageView />} />
        <Route path="/settings" element={<SettingsView />} />
        <Route path="*" element={<Navigate to="/overview" replace />} />
      </Route>
    </Routes>
  )
}

export default App
