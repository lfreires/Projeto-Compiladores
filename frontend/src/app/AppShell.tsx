import { useEffect, useState } from 'react'
import { Outlet } from 'react-router'
import { useQueryClient } from '@tanstack/react-query'
import { Menu, X } from 'lucide-react'
import { connectLive, type LiveStatus } from '../api/live'
import { USE_FIXTURES } from '../api/client'
import { useDevices } from '../api/queries'
import { ThemeToggle } from '../components/ThemeToggle'
import { LoadingState } from '../components/LoadingState'
import { ErrorState } from '../components/ErrorState'
import { EmptyState } from '../components/EmptyState'
import { ConnectionStatus } from '../features/dashboard/ConnectionStatus'
import { Sidebar } from './Sidebar'
import { MobileNav } from './MobileNav'
import type { DeviceSelection } from './useDeviceSelection'

export function AppShell() {
  const [menu, setMenu] = useState(false)
  const [selected, setSelected] = useState('')
  const [live, setLive] = useState<LiveStatus>(USE_FIXTURES ? 'fixtures' : 'connecting')
  const client = useQueryClient()
  const devices = useDevices()
  const deviceId =
    devices.data?.find((device) => device.id === selected)?.id ?? devices.data?.[0]?.id ?? ''

  useEffect(() => connectLive(client, setLive, USE_FIXTURES), [client])

  return (
    <div className="min-h-screen lg:pl-60">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-lg focus:bg-card focus:p-3"
      >
        Ir para o conteúdo
      </a>
      <Sidebar />
      <header className="border-b bg-card px-4 sm:px-8">
        <div className="mx-auto flex min-h-20 max-w-7xl flex-wrap items-center justify-between gap-3 py-3">
          <div className="flex items-center gap-3">
            <button
              className="flex size-11 items-center justify-center rounded-lg border lg:hidden"
              aria-label={menu ? 'Fechar menu' : 'Abrir menu'}
              aria-expanded={menu}
              aria-controls="mobile-nav"
              onClick={() => setMenu(!menu)}
            >
              {menu ? <X aria-hidden="true" size={20} /> : <Menu aria-hidden="true" size={20} />}
            </button>
            <span className="text-sm font-medium lg:hidden">Newton</span>
            <span className="hidden text-sm text-muted-foreground lg:inline">
              Visão da operação
            </span>
          </div>
          <ThemeToggle />
        </div>
        <MobileNav open={menu} onNavigate={() => setMenu(false)} />
      </header>
      <main id="main" className="mx-auto max-w-7xl space-y-7 p-4 sm:p-8 lg:p-10">
        <ConnectionStatus live={live} />
        {devices.isPending && <LoadingState />}
        {devices.isError && <ErrorState retry={() => void devices.refetch()} />}
        {devices.isSuccess &&
          (devices.data.length === 0 ? (
            <EmptyState
              title="Nenhuma central cadastrada"
              detail="As centrais aparecerão após o primeiro contato com o servidor."
            />
          ) : (
            <Outlet
              context={
                {
                  deviceId,
                  devices: devices.data,
                  onDeviceChange: setSelected,
                } satisfies DeviceSelection
              }
            />
          ))}
        <footer className="flex flex-wrap justify-between gap-2 border-t pt-5 text-xs text-muted-foreground">
          <span>Newton · Sistema perimétrico</span>
          <span>Horários no fuso deste navegador</span>
        </footer>
      </main>
    </div>
  )
}
