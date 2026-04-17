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
          'flex items-center min-h-[36px] rounded-sm transition-colors',
          'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring',
          // When collapsed, center the icon in the 56px-wide sidebar; when
          // expanded, left-align with gap to the label.
          collapsed
            ? 'justify-center px-0 gap-0'
            : 'px-4 gap-3',
          isActive
            ? 'border-l-[3px] border-sidebar-primary bg-sidebar-accent'
            : 'border-l-[3px] border-transparent hover:bg-sidebar-accent',
          // Pull icon back left by the 3px border so the icon itself stays
          // visually centered in the rail regardless of active state.
          collapsed ? '-ml-[3px]' : (isActive ? 'pl-[13px]' : ''),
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
