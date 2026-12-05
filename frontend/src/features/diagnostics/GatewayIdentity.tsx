import type { components } from '../../api/schema'
import { resetReasonLabel } from '../../lib/domain'
import { dateTime } from '../../lib/format'
import { RelativeTime } from '../../components/RelativeTime'
import { Wifi, WifiOff } from 'lucide-react'

export function GatewayIdentity({ device }: { device: components['schemas']['DeviceOverview'] }) {
  const Icon = device.online ? Wifi : WifiOff
  const fields = [
    ['Firmware', device.fw_version ?? 'Não informado'],
    ['Identificador do boot', device.boot_id ?? 'Não informado'],
    ['Motivo do último reset', resetReasonLabel(device.reset_reason)],
    [device.online ? 'Online desde' : 'Offline desde', dateTime(device.online_changed_at)],
    ['Última mensagem', dateTime(device.last_seen_at)],
  ]
  return (
    <section aria-label="Informações do gateway" className="panel space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="section-title">Informações do gateway</h2>
        <span className={`badge tone-${device.online ? 'ok' : 'muted'}`}>
          <Icon size={15} aria-hidden="true" />
          {device.online ? 'Online' : 'Offline'}
        </span>
      </div>
      {device.stale && (
        <p role="status" className="tone-warning rounded-lg p-3 text-sm">
          Desatualizado — exibindo os últimos dados conhecidos.
        </p>
      )}
      <dl className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {fields.map(([label, value]) => (
          <div key={label} className="min-w-0 space-y-1">
            <dt className="text-xs text-muted-foreground">{label}</dt>
            <dd className="break-words text-sm font-medium tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
      <p className="border-t pt-4 text-xs text-muted-foreground">
        <RelativeTime value={device.last_seen_at} />
      </p>
    </section>
  )
}
