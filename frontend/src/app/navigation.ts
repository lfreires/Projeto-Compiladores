import { History, LayoutDashboard, ClipboardList, ChartNoAxesColumn, Activity } from 'lucide-react'

const navigation = [
  { to: '/', label: 'Painel', icon: LayoutDashboard },
  { to: '/historico', label: 'Histórico', icon: History },
  { to: '/estatisticas', label: 'Estatísticas', icon: ChartNoAxesColumn },
]
export function navigationFor(role: string | undefined) {
  return role === 'admin'
    ? [
        ...navigation,
        { to: '/diagnostico', label: 'Diagnóstico', icon: Activity },
        { to: '/auditoria', label: 'Auditoria', icon: ClipboardList },
      ]
    : navigation
}

export function navigationSearch(search: string) {
  const original = new URLSearchParams(search)
  const shared = new URLSearchParams()
  for (const key of ['device_id', 'fixture', 'command', 'login', 'disarm']) {
    const value = original.get(key)
    if (value !== null) shared.set(key, value)
  }
  return shared.size ? `?${shared}` : ''
}
