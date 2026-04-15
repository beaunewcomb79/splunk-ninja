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
      {/* Logo area — ninja icon */}
      <div className="flex items-center min-h-[56px] px-2">
        <img
          src="/static/app/Splunk_Ninja/images/ninja-icon.png"
          alt="Splunk Ninja"
          className="w-[36px] h-[36px] rounded-full object-cover shrink-0"
        />
        {!collapsed && (
          <span className="ml-2 text-foreground font-semibold text-sm whitespace-nowrap">
            Splunk Ninja
          </span>
        )}
      </div>

      {/* Nav */}
      <nav aria-label="Main navigation" className="flex flex-col gap-1 px-1 flex-1">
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

      {/* Health indicator footer */}
      <div className="px-4 pb-4">
        <HealthDot collapsed={collapsed} />
      </div>
    </aside>
  )
}
