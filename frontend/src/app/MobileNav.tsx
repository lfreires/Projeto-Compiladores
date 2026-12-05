import { NavLink, useLocation } from 'react-router'
import { navigationFor, navigationSearch } from './navigation'
import { useMe } from '../api/queries'
import { UserMenu } from './UserMenu'

export function MobileNav({ open, onNavigate }: { open: boolean; onNavigate: () => void }) {
  const location = useLocation()
  const me = useMe()
  if (!open) return null

  return (
    <nav
      id="mobile-nav"
      aria-label="Principal móvel"
      className="flex flex-col gap-3 border-t py-3 lg:hidden"
    >
      <div className="flex flex-wrap gap-2">
        {navigationFor(me.data?.role).map(({ to, label }) => (
          <NavLink
            end
            key={to}
            onClick={onNavigate}
            to={`${to}${navigationSearch(location.search)}`}
            className={({ isActive }) =>
              `rounded-lg px-4 py-3 text-sm ${isActive ? 'bg-muted font-semibold' : ''}`
            }
          >
            {label}
          </NavLink>
        ))}
      </div>
      <UserMenu />
    </nav>
  )
}
