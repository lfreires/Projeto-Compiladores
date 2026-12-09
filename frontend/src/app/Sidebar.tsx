import { NavLink, useLocation } from 'react-router'
import { Activity, Shield } from 'lucide-react'
import { navigationFor, navigationSearch } from './navigation'
import { useMe } from '../api/queries'

export function Sidebar() {
  const location = useLocation()
  const me = useMe()

  return (
    <aside className="fixed inset-y-0 left-0 hidden w-60 flex-col border-r bg-card p-6 lg:flex">
      <div className="flex items-center gap-3">
        <span className="flex size-10 items-center justify-center rounded-xl bg-primary text-primary-foreground">
          <Shield aria-hidden="true" size={23} />
        </span>
        <div>
          <span className="text-lg font-semibold tracking-tight">Projeto Embarcados</span>
          <p className="text-xs text-muted-foreground">Monitoramento perimétrico</p>
        </div>
      </div>
      <p className="eyebrow mt-12 mb-4">Monitoramento</p>
      <nav aria-label="Principal" className="space-y-2">
        {navigationFor(me.data?.role).map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={`${to}${navigationSearch(location.search)}`}
            end
            className={({ isActive }) =>
              `flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm font-medium ${
                isActive ? 'bg-muted text-foreground' : 'text-muted-foreground hover:bg-muted'
              }`
            }
          >
            <Icon size={18} aria-hidden="true" />
            {label}
          </NavLink>
        ))}
      </nav>
      <div className="mt-auto border-t pt-5 text-xs text-muted-foreground">
        <Activity size={16} aria-hidden="true" className="mb-2" />
        Estados reportados pela central.
        <br />
        Painel de acompanhamento.
      </div>
    </aside>
  )
}
