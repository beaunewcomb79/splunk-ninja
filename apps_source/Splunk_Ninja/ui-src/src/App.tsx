import { Routes, Route, Navigate } from 'react-router-dom'
import { useEffect } from 'react'
import { AppShell } from '@/components/layout/AppShell'
import { DashboardsView } from '@/views/DashboardsView'
import { ThemesView } from '@/views/ThemesView'
import { LogsView } from '@/views/LogsView'
import { SettingsView } from '@/views/SettingsView'
import { useGatewayHealth } from '@/hooks/useGatewayHealth'
import { useGatewayStore } from '@/stores/gatewayStore'
import { getGatewayConfig } from '@/lib/splunk'

function App() {
  const hydrateFromKV = useGatewayStore((s) => s.hydrateFromKV)

  // Load saved config from KV Store on mount
  useEffect(() => {
    getGatewayConfig().then((config) => {
      if (config?.gateway_url) {
        hydrateFromKV(config.gateway_url, config.auth_token || '')
      } else {
        hydrateFromKV('', '')
      }
    }).catch(() => {
      // KV Store unavailable (e.g., not in Splunk context) — mark hydration complete with empty config
      hydrateFromKV('', '')
    })
  }, [hydrateFromKV])

  // Start health polling
  useGatewayHealth()

  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/dashboards" element={<DashboardsView />} />
        <Route path="/themes" element={<ThemesView />} />
        <Route path="/logs" element={<LogsView />} />
        <Route path="/settings" element={<SettingsView />} />
        <Route path="*" element={<Navigate to="/dashboards" replace />} />
      </Route>
    </Routes>
  )
}

export default App
