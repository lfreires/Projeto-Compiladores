import type { components } from '../../api/schema'
import {
  centralPresentation,
  faultPresentation,
  faultCodeLabel,
  originLabel,
  zonePresentation,
} from '../../lib/domain'
import { dateTime } from '../../lib/format'
import { StatusBadge } from '../../components/StatusBadge'
import { TestBadge } from '../../components/TestBadge'

export function EventRow({
  event,
  mobile = false,
}: {
  event: components['schemas']['EventOut']
  mobile?: boolean
}) {
  const presentation = faultPresentation(event)
  const Icon = presentation.icon
  const state = event.zone_state
    ? zonePresentation(event.zone_state)
    : event.central_state
      ? centralPresentation(event.central_state)
      : null
  const title = (
    <span className="flex items-start gap-2 font-medium">
      <Icon className="mt-0.5 shrink-0" size={16} aria-hidden="true" />
      {presentation.label}
    </span>
  )
  const details = (
    <div className="flex flex-wrap gap-2">
      {state && <StatusBadge status={state} />}
      {event.degraded && <span className="badge tone-warning">Degradado</span>}
      {event.test && <TestBadge />}
    </div>
  )
  if (mobile)
    return (
      <article className="panel space-y-4">
        {title}
        {details}
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-xs">
          <dt className="text-muted-foreground">Zona</dt>
          <dd>{event.zone ?? '—'}</dd>
          <dt className="text-muted-foreground">Dispositivo</dt>
          <dd className="tabular-nums">{dateTime(event.device_ts)}</dd>
          <dt className="text-muted-foreground">Recebimento</dt>
          <dd className="tabular-nums">{dateTime(event.received_at)}</dd>
          <dt className="text-muted-foreground">Origem</dt>
          <dd>{originLabel(event.origin)}</dd>
          <dt className="text-muted-foreground">Incidente</dt>
          <dd>{event.incident_id ? `#${event.incident_id}` : '—'}</dd>
          {(event.reason || event.fault_code) && (
            <>
              <dt className="text-muted-foreground">Detalhe</dt>
              <dd className="break-all">{faultCodeLabel(event.fault_code) ?? event.reason}</dd>
            </>
          )}
        </dl>
      </article>
    )
  return (
    <tr className="border-t align-top">
      <td className="p-4">
        <div className="space-y-2">
          {title}
          {details}
          {(event.fault_code || event.reason) && (
            <p className="break-all text-xs text-muted-foreground">
              {faultCodeLabel(event.fault_code) ?? event.reason}
            </p>
          )}
        </div>
      </td>
      <td className="p-4">{event.zone ?? '—'}</td>
      <td className="p-4 text-xs tabular-nums">
        <div>{dateTime(event.device_ts)}</div>
        <div className="mt-2 text-muted-foreground">Recebido {dateTime(event.received_at)}</div>
      </td>
      <td className="p-4 text-xs">
        <p>{originLabel(event.origin)}</p>
        <p className="mt-2 text-muted-foreground">
          {event.incident_id ? `Incidente #${event.incident_id}` : 'Sem incidente'}
        </p>
      </td>
    </tr>
  )
}
