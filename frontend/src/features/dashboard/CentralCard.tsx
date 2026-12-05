import { Clock3, TriangleAlert, Wifi, WifiOff } from 'lucide-react'
import type { components } from '../../api/schema'
import { centralPresentation, originLabel, degradedModeText } from '../../lib/domain'
import { StatusBadge } from '../../components/StatusBadge'
import { TestBadge } from '../../components/TestBadge'
import { RelativeTime } from '../../components/RelativeTime'
import { dateTime } from '../../lib/format'
import type { ReactNode } from 'react'

export function CentralCard({
  device,
  children,
}: {
  device: components['schemas']['DeviceOverview']
  children?: ReactNode
}) {
  const ConnectionIcon = device.online ? Wifi : WifiOff
  return (
    <section
      className={`panel ${device.stale ? 'bg-muted/30' : ''}`}
      aria-label="Estado da central"
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="eyebrow mb-3">Estado da central</p>
          <h2 className="mb-4 text-xl font-semibold">{device.id}</h2>
          <div className="flex flex-wrap gap-2">
            <StatusBadge status={centralPresentation(device.central_state)} />
            {device.state_test && <TestBadge />}
          </div>
        </div>
        <span className={`badge ${device.online ? 'tone-ok' : 'tone-muted'}`}>
          <ConnectionIcon size={15} aria-hidden="true" />
          {device.online ? 'Online' : 'Offline'}
        </span>
      </div>
      {device.degraded === true && (
        <p
          role="status"
          className="tone-warning mt-5 flex items-center gap-2 rounded-lg p-3 text-sm font-medium"
        >
          <TriangleAlert className="shrink-0" size={18} aria-hidden="true" />
          {degradedModeText}
        </p>
      )}
      {device.stale && (
        <p className="tone-warning mt-5 flex items-center gap-2 rounded-lg p-3 text-sm font-medium">
          <TriangleAlert className="shrink-0" size={18} aria-hidden="true" />
          Desatualizado — exibindo o último estado conhecido.
        </p>
      )}
      <div className="mt-6 flex flex-wrap gap-x-8 gap-y-3 border-t pt-4 text-xs text-muted-foreground">
        <div className="flex items-center gap-2">
          <Clock3 size={14} aria-hidden="true" />
          <RelativeTime value={device.last_seen_at} />
        </div>
        <span>Origem: {originLabel(device.state_origin)}</span>
        <span>
          Última mensagem: <span className="tabular-nums">{dateTime(device.last_seen_at)}</span>
        </span>
      </div>
      {children}
    </section>
  )
}
