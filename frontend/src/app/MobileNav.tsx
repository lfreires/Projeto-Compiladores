import { NavLink, useLocation } from 'react-router'
import { navigation } from './navigation'

export function MobileNav({ open, onNavigate }: { open: boolean; onNavigate: () => void }) {
  const location = useLocation()
  if (!open) return null

  return (
    <nav
      id="mobile-nav"
      aria-label="Principal móvel"
      className="flex gap-2 border-t py-3 lg:hidden"
    >
      {navigation.map(({ to, label }) => (
        <NavLink
          end
          key={to}
          onClick={onNavigate}
          to={`${to}${location.search}`}
          className={({ isActive }) =>
            `rounded-lg px-4 py-3 text-sm ${isActive ? 'bg-muted font-semibold' : ''}`
          }
        >
          {label}
        </NavLink>
      ))}
    </nav>
  )
}
