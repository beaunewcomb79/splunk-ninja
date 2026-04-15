import { useState } from 'react'
import { LayoutGrid, Palette, ScrollText, Settings } from 'lucide-react'
import { NavItem } from './NavItem'
import { HealthDot } from '@/components/health/HealthDot'

const NAV_ITEMS = [
  { icon: LayoutGrid, label: 'Dashboards', to: '/dashboards' },
  { icon: Palette, label: 'Themes', to: '/themes' },
  { icon: ScrollText, label: 'Logs', to: '/logs' },
  { icon: Settings, label: 'Settings', to: '/settings' },
] as const

export function Sidebar() {
  const [collapsed, setCollapsed] = useState(true)

  return (
    <aside
      onMouseEnter={() => setCollapsed(false)}
      onMouseLeave={() => setCollapsed(true)}
      className={[
        'fixed top-0 left-0 h-full z-40 flex flex-col bg-[#0B1520] border-r border-white/8',
        'transition-all duration-200 ease-in-out overflow-hidden',
        collapsed ? 'w-[56px]' : 'w-[220px]',
      ].join(' ')}
    >
      {/* Nav — pushed to top */}
      <nav aria-label="Main navigation" className="flex flex-col gap-1 px-1 pt-[16px] flex-1">
        {NAV_ITEMS.map((item) => (
          <NavItem
            key={item.to}
            icon={item.icon}
            label={item.label}
            to={item.to}
            collapsed={collapsed}
          />
        ))}
      </nav>

      {/* Ninja branding + health — pinned to bottom */}
      <div className="flex flex-col gap-[8px] px-2 pb-4">
        {/* Ninja icon + name */}
        <div className="flex items-center min-h-[40px]">
          <img
            src="/static/app/Splunk_Ninja/images/ninja-icon.png"
            alt="Splunk Ninja"
            className="w-[32px] h-[32px] rounded-full object-cover shrink-0"
          />
          {!collapsed && (
            <span className="ml-2 text-foreground font-semibold text-sm whitespace-nowrap">
              Splunk Ninja
            </span>
          )}
        </div>

        {/* Health indicator */}
        <HealthDot collapsed={collapsed} />
      </div>
    </aside>
  )
}
