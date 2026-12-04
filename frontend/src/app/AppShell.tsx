import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router'
import { useQueryClient } from '@tanstack/react-query'
import { Activity, History, LayoutDashboard, Menu, Shield, X } from 'lucide-react'
import { connectLive, type LiveStatus } from '../api/live'
import { USE_FIXTURES } from '../api/client'
import { useDevices } from '../api/queries'
import { ThemeToggle } from '../components/ThemeToggle'
import { LoadingState } from '../components/LoadingState'
import { ErrorState } from '../components/ErrorState'
import { EmptyState } from '../components/EmptyState'
import { ConnectionStatus } from '../features/dashboard/ConnectionStatus'

export function AppShell() {
  const [menu, setMenu] = useState(false)
  const [selected, setSelected] = useState('')
  const [live, setLive] = useState<LiveStatus>(USE_FIXTURES ? 'fixtures' : 'connecting')
  const client = useQueryClient()
  const devices = useDevices()
  const location = useLocation()
  const deviceId = devices.data?.find(device => device.id === selected)?.id ?? devices.data?.[0]?.id ?? ''
  useEffect(() => connectLive(client, setLive, USE_FIXTURES), [client])
  const navigation = [{ to: '/', label: 'Painel', icon: LayoutDashboard }, { to: '/historico', label: 'Histórico', icon: History }]
  return <div className="min-h-screen lg:pl-60">
    <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-lg focus:bg-card focus:p-3">Ir para o conteúdo</a>
    <aside className="fixed inset-y-0 left-0 hidden w-60 flex-col border-r bg-card p-6 lg:flex">
      <div className="flex items-center gap-3"><span className="flex size-10 items-center justify-center rounded-xl bg-primary text-primary-foreground"><Shield aria-hidden="true" size={23} /></span><div><span className="text-lg font-semibold tracking-tight">Newton</span><p className="text-xs text-muted-foreground">Monitoramento perimétrico</p></div></div>
      <p className="eyebrow mt-12 mb-4">Monitoramento</p>
      <nav aria-label="Principal" className="space-y-2">{navigation.map(({ to, label, icon: Icon }) => <NavLink key={to} to={`${to}${location.search}`} end className={({ isActive }) => `flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm font-medium ${isActive ? 'bg-muted text-foreground' : 'text-muted-foreground hover:bg-muted'}`}><Icon size={18} aria-hidden="true" />{label}</NavLink>)}</nav>
      <div className="mt-auto border-t pt-5 text-xs text-muted-foreground"><Activity size={16} aria-hidden="true" className="mb-2" />Estados reportados pela central.<br />Painel de acompanhamento.</div>
    </aside>
    <header className="border-b bg-card px-4 sm:px-8">
      <div className="mx-auto flex min-h-20 max-w-7xl flex-wrap items-center justify-between gap-3 py-3">
        <div className="flex items-center gap-3"><button className="flex size-11 items-center justify-center rounded-lg border lg:hidden" aria-label={menu ? 'Fechar menu' : 'Abrir menu'} aria-expanded={menu} aria-controls="mobile-nav" onClick={() => setMenu(!menu)}>{menu ? <X aria-hidden="true" size={20} /> : <Menu aria-hidden="true" size={20} />}</button><span className="text-sm font-medium lg:hidden">Newton</span><span className="hidden text-sm text-muted-foreground lg:inline">Visão da operação</span></div>
        <ThemeToggle />
      </div>
      {menu && <nav id="mobile-nav" aria-label="Principal móvel" className="flex gap-2 border-t py-3 lg:hidden">{navigation.map(({ to, label }) => <NavLink end key={to} onClick={() => setMenu(false)} to={`${to}${location.search}`} className={({ isActive }) => `rounded-lg px-4 py-3 text-sm ${isActive ? 'bg-muted font-semibold' : ''}`}>{label}</NavLink>)}</nav>}
    </header>
    <main id="main" className="mx-auto max-w-7xl space-y-7 p-4 sm:p-8 lg:p-10">
      <ConnectionStatus live={live} />
      {devices.isPending ? <LoadingState /> : devices.isError ? <ErrorState retry={() => void devices.refetch()} /> : devices.data.length === 0 ? <EmptyState title="Nenhuma central cadastrada" detail="As centrais aparecerão após o primeiro contato com o servidor." /> : <>
        <div className="flex flex-wrap items-end justify-between gap-4"><div><p className="eyebrow mb-2">Monitoramento</p><h1 className="text-3xl font-semibold tracking-tight">{location.pathname === '/historico' ? 'Histórico de eventos' : 'Painel da central'}</h1><p className="mt-2 text-sm text-muted-foreground">{location.pathname === '/historico' ? 'Acompanhe os registros recebidos da central.' : 'Estado reportado, cobertura e atividade recente.'}</p></div><label className="flex flex-col gap-2 text-xs font-medium text-muted-foreground">Central<select className="min-h-11 min-w-48 rounded-lg border bg-card px-3 text-sm text-foreground" value={deviceId} onChange={event => setSelected(event.target.value)}>{devices.data.map(device => <option key={device.id} value={device.id}>{device.id}</option>)}</select></label></div>
        <Outlet context={{ deviceId }} />
      </>}
      <footer className="flex flex-wrap justify-between gap-2 border-t pt-5 text-xs text-muted-foreground"><span>Newton · Sistema perimétrico</span><span>Horários no fuso deste navegador</span></footer>
    </main>
  </div>
}
