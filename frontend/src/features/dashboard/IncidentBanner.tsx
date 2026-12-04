import { Siren } from 'lucide-react'
import type { components } from '../../api/schema'
import { TestBadge } from '../../components/TestBadge'
import { dateTime } from '../../lib/format'
export function IncidentBanner({ incident }: { incident: components['schemas']['IncidentOut'] }) {
  return (
    <section
      aria-live="assertive"
      aria-atomic="true"
      className="tone-alarm flex items-start gap-4 rounded-xl border p-5"
    >
      <Siren className="mt-1 shrink-0" aria-hidden="true" size={24} />
      <div className="min-w-0 space-y-2">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="font-semibold">Incidente #{incident.id} em andamento</h2>
          {incident.test && <TestBadge />}
        </div>
        <p className="text-sm">
          Zonas {incident.zones.join(', ')} ·{' '}
          {incident.confirmed ? 'Confirmado' : 'Aguardando confirmação'}
          {incident.degraded ? ' · Degradado' : ''}
        </p>
        <p className="text-xs tabular-nums">Aberto em {dateTime(incident.opened_at)}</p>
      </div>
    </section>
  )
}
