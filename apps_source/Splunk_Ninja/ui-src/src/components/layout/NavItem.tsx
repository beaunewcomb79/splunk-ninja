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
          'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#62929E]',
          isActive
            ? 'border-l-[3px] border-[#62929E] bg-[#1E2428] pl-[13px]'
            : 'border-l-[3px] border-transparent hover:bg-[#1E2428]',
        ].join(' ')
      }
    >
      {({ isActive }) => (
        <>
          <Icon
            className={[
              'h-5 w-5 shrink-0 transition-colors',
              isActive
                ? 'text-[#62929E]'
                : 'text-[#8A9BA8] hover:text-[#E8EEF2]',
            ].join(' ')}
          />
          {!collapsed && (
            <span className="text-[12px] font-normal leading-[1.3] text-[#E8EEF2]">
              {label}
            </span>
          )}
        </>
      )}
    </NavLink>
  )
}
