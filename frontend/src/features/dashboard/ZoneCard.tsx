import { Circle, CircleDot, TriangleAlert } from 'lucide-react'
import type { components } from '../../api/schema'
import { zonePresentation } from '../../lib/domain'
import { zoneInfo } from '../../lib/zones'
import { StatusBadge } from '../../components/StatusBadge'
import { TestBadge } from '../../components/TestBadge'

export function ZoneCard({
  zone,
  test,
}: {
  zone: components['schemas']['ZoneOut']
  test: boolean
}) {
  const presentation = zonePresentation(zone.state)
  const Icon = presentation.icon
  const info = zoneInfo(zone.zone)
  return (
    <article className="panel flex h-full flex-col gap-4" aria-label={`Zona ${zone.zone}`}>
      <div className="flex items-center justify-between">
        <span
          className={`flex size-10 items-center justify-center rounded-lg tone-${presentation.tone}`}
        >
          <Icon
            size={21}
            aria-hidden="true"
            className={presentation.pulse ? 'motion-safe:animate-pulse' : ''}
          />
        </span>
        <span className="font-mono text-xs text-muted-foreground">
          Z{zone.zone.toString().padStart(2, '0')}
        </span>
      </div>
      <div>
        <h3 className="font-semibold">Zona {zone.zone}</h3>
        <p className="mt-1 text-xs text-muted-foreground">{info.name}</p>
      </div>
      <div aria-live="polite" aria-atomic="true">
        <StatusBadge status={presentation} />
      </div>
      <div className="flex flex-wrap gap-2">
        {test && <TestBadge />}
        {(zone.deg || zone.state === 'AL_DEG') && (
          <span className="badge tone-warning">Degradada</span>
        )}
        {zone.fault && (
          <span className="badge tone-warning">
            <TriangleAlert size={13} aria-hidden="true" />
            Falha
          </span>
        )}
      </div>
      <div className="mt-auto space-y-2 border-t pt-3 text-xs text-muted-foreground">
        {([zone.sensor_a, zone.sensor_b] as const).map((value, index) => {
          const SensorIcon = value ? CircleDot : Circle
          return value !== null ? (
            <div key={index} className="flex items-center justify-between gap-2">
              <span>{info.sensors[index]}</span>
              <span className="flex items-center gap-1">
                <SensorIcon size={12} aria-hidden="true" />
                {value ? 'Ativo' : 'Inativo'}
              </span>
            </div>
          ) : null
        })}
        {zone.sensor_a === null && zone.sensor_b === null && <p>Sensores não informados</p>}
      </div>
    </article>
  )
}
