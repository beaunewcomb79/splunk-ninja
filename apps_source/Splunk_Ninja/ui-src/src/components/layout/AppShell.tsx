import { Outlet } from 'react-router-dom'
import { Sidebar } from './Sidebar'
import { DashboardCompleteModal } from '@/components/dashboard/DashboardCompleteModal'
import { GatewayBanner } from '@/components/health/GatewayBanner'
import { ReadinessBanner } from '@/components/health/ReadinessBanner'
import { RunningNotice } from '@/components/run/RunningNotice'
import { useGatewayStore } from '@/stores/gatewayStore'

export function AppShell() {
  const usable = useGatewayStore((s) => s.status !== 'error' && !s.tokenRefused)

  return (
    <div className="relative bg-app-gradient">
      <Sidebar />
      <main
        className="transition-all duration-200 ease-in-out ml-[56px] p-[24px]"
      >
        {usable ? <ReadinessBanner /> : <GatewayBanner />}
        <RunningNotice />
        <Outlet />
      </main>
      <DashboardCompleteModal />
    </div>
  )
}
