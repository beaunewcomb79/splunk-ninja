import { NavLink } from 'react-router-dom'

interface NavItemProps {
  icon: React.ElementType
  label: string
  to: string
  collapsed: boolean
}

export function NavItem({ icon: Icon, label, to, collapsed }: NavItemProps) {
  return (
    <NavLink
      to={to}
      aria-label={collapsed ? label : undefined}
      title={collapsed ? label : undefined}
      className={({ isActive }) =>
        [
          'flex items-center gap-3 min-h-[36px] px-4 rounded-sm transition-colors',
          'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring',
          isActive
            ? 'border-l-[3px] border-sidebar-primary bg-sidebar-accent pl-[13px]'
            : 'border-l-[3px] border-transparent hover:bg-sidebar-accent',
        ].join(' ')
      }
    >
      {({ isActive }) => (
        <>
          <Icon
            className={[
              'h-5 w-5 shrink-0 transition-colors',
              isActive
                ? 'text-sidebar-primary'
                : 'text-muted-foreground hover:text-foreground',
            ].join(' ')}
          />
          {!collapsed && (
            <span className="text-[12px] font-normal leading-[1.3] text-foreground">
              {label}
            </span>
          )}
        </>
      )}
    </NavLink>
  )
}
