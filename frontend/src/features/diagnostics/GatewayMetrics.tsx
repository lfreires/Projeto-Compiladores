import { Cpu, Wifi, ListOrdered, Trash2, RefreshCw, Timer } from 'lucide-react'
import type { components } from '../../api/schema'
import { kilobytes, wifiSignal, diagnosticCount, uptime } from '../../lib/diagnostics'
import { dateTime } from '../../lib/format'

export function GatewayMetrics({
  diag,
}: {
  diag: NonNullable<components['schemas']['DeviceOverview']['diag']>
}) {
  const cards = [
    {
      label: 'Memória livre',
      value: kilobytes(diag.free_heap),
      detail: `Mínima: ${kilobytes(diag.min_free_heap)}`,
      icon: Cpu,
    },
    {
      label: 'Sinal Wi-Fi',
      value: wifiSignal(diag.wifi_rssi),
      detail: 'Sinal reportado pelo gateway',
      icon: Wifi,
    },
    {
      label: 'Fila de envio',
      value: diagnosticCount(diag.outbox_depth),
      detail: 'Mensagens aguardando envio',
      icon: ListOrdered,
    },
    {
      label: 'Descartes da fila',
      value: diagnosticCount(diag.outbox_dropped),
      detail: 'Mensagens descartadas desde o boot',
      icon: Trash2,
    },
    {
      label: 'Reconexões MQTT',
      value: diagnosticCount(diag.mqtt_reconnects),
      detail: 'Reconexões desde o boot',
      icon: RefreshCw,
    },
    {
      label: 'Tempo ligado',
      value: uptime(diag.uptime_ms),
      detail: 'Tempo no instante do diagnóstico',
      icon: Timer,
    },
  ]
  return (
    <section aria-label="Saúde do gateway" className="space-y-4">
      <h2 className="section-title">Saúde do gateway</h2>
      <p className="text-xs text-muted-foreground">
        Horário do diagnóstico:{' '}
        <span className="tabular-nums">
          {dateTime(typeof diag.ts === 'string' ? diag.ts : null)}
        </span>
      </p>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {cards.map(({ label, value, detail, icon: Icon }) => (
          <article key={label} className="panel min-w-0 space-y-3">
            <h3 className="flex items-center gap-2 text-sm text-muted-foreground">
              <Icon size={18} aria-hidden="true" />
              {label}
            </h3>
            <p className="break-words text-2xl font-semibold tabular-nums">{value}</p>
            <p className="text-xs text-muted-foreground">{detail}</p>
          </article>
        ))}
      </div>
    </section>
  )
}
