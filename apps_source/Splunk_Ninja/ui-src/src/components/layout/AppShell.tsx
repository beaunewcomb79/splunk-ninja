import { Outlet } from 'react-router-dom'
import { Sidebar } from './Sidebar'
import { GatewayBanner } from '@/components/health/GatewayBanner'
import { useGatewayStore } from '@/stores/gatewayStore'

export function AppShell() {
  const status = useGatewayStore((s) => s.status)

  return (
    <div className="min-h-screen bg-[#141A1E]">
      <Sidebar />
      <main
        className="transition-all duration-200 ease-in-out ml-[56px] p-[24px]"
      >
        {status === 'error' && <GatewayBanner />}
        <Outlet />
      </main>
    </div>
  )
}
