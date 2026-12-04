import { History, LayoutDashboard, ClipboardList } from 'lucide-react'

const navigation = [
  { to: '/', label: 'Painel', icon: LayoutDashboard },
  { to: '/historico', label: 'Histórico', icon: History },
]
export function navigationFor(role: string | undefined) {
  return role === 'admin'
    ? [...navigation, { to: '/auditoria', label: 'Auditoria', icon: ClipboardList }]
    : navigation
}
