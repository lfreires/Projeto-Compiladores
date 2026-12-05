import { History, LayoutDashboard, ClipboardList, ChartNoAxesColumn } from 'lucide-react'

const navigation = [
  { to: '/', label: 'Painel', icon: LayoutDashboard },
  { to: '/historico', label: 'Histórico', icon: History },
  { to: '/estatisticas', label: 'Estatísticas', icon: ChartNoAxesColumn },
]
export function navigationFor(role: string | undefined) {
  return role === 'admin'
    ? [...navigation, { to: '/auditoria', label: 'Auditoria', icon: ClipboardList }]
    : navigation
}
