import { useState } from 'react'
import { NavLink } from 'react-router-dom'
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
      {/* Ninja icon — links to Overview, above nav items */}
      <NavLink
        to="/overview"
        aria-label="Splunk Ninja Overview"
        title={collapsed ? 'Splunk Ninja' : undefined}
        className={({ isActive }) => [
          'flex items-center gap-[8px] min-h-[56px] px-[10px] transition-colors',
          'border-b border-white/5',
          isActive ? 'bg-sidebar-accent' : 'hover:bg-sidebar-accent/50',
        ].join(' ')}
      >
        <img
          src="/static/app/Splunk_Ninja/images/ninja-icon.png"
          alt="Splunk Ninja"
          className="w-[36px] h-[36px] rounded-full object-cover shrink-0"
        />
        {!collapsed && (
          <span className="text-foreground font-semibold text-sm whitespace-nowrap">
            Splunk Ninja
          </span>
        )}
      </NavLink>

      {/* Nav items */}
      <nav aria-label="Main navigation" className="flex flex-col gap-1 px-1 pt-[8px] flex-1">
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

      {/* Health indicator — pinned to bottom */}
      <div className="px-4 pb-4">
        <HealthDot collapsed={collapsed} />
      </div>
    </aside>
  )
}
