import { useSearchParams } from 'react-router'
import { ApiError } from '../../api/errors'
import { useEvents } from '../../api/queries'
import { DeviceSelector } from '../../app/DeviceSelector'
import { useDeviceSelection } from '../../app/useDeviceSelection'
import { LoadingState } from '../../components/LoadingState'
import { ErrorState } from '../../components/ErrorState'
import { EmptyState } from '../../components/EmptyState'
import { PageHeading } from '../../components/PageHeading'
import { PeriodFields } from '../../components/PeriodFields'
import { ZoneFilter } from '../../components/ZoneFilter'
import { IncludeTests } from '../../components/IncludeTests'
import { eventTypes } from '../../lib/domain'
import { relativePeriod } from '../../lib/period'
import type { EventFilters } from '../../api/client'
import { historyRange, readHistoryFilters, updateHistoryFilters } from './historyFilters'
import { EventTable } from './EventTable'

export function History() {
  const { deviceId, devices, onDeviceChange } = useDeviceSelection()
  const [params, setParams] = useSearchParams()
  const filters = readHistoryFilters(params)
  const range = historyRange(params)
  const ready = range.period !== 'custom' || Boolean(range.start && range.end)
  const events = useEvents({ ...filters, device_id: deviceId }, relativePeriod(range.period), ready)
  const invalid = events.error instanceof ApiError && events.error.status === 422
  const update = (values: Record<string, string | number | boolean | null | undefined>) =>
    setParams((previous) => updateHistoryFilters(previous, values))
  return (
    <>
      <PageHeading
        title="Histórico de eventos"
        description="Filtre os registros recebidos da central. Compartilhe o endereço para manter os filtros."
      >
        <DeviceSelector devices={devices} value={deviceId} onChange={onDeviceChange} />
      </PageHeading>
      <form
        aria-label="Filtros do histórico"
        className="panel space-y-4"
        onSubmit={(event) => event.preventDefault()}
      >
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <ZoneFilter value={filters.zone} onChange={(zone) => update({ zone })} />
          <label className="grid gap-2 text-sm font-medium">
            Tipo de evento
            <select
              className="min-h-11 min-w-0 rounded-lg border bg-card px-3"
              value={filters.type ?? ''}
              onChange={(event) => update({ type: event.target.value as EventFilters['type'] })}
            >
              <option value="">Todos os tipos</option>
              {Object.entries(eventTypes).map(([type, item]) => (
                <option key={type} value={type}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          <PeriodFields
            value={range}
            allowAll
            onChange={(value) =>
              update({ period: value.period, start: value.start, end: value.end })
            }
          />
          <IncludeTests
            checked={filters.include_test ?? true}
            onChange={(include_test) => update({ include_test })}
          />
        </div>
        {!ready && (
          <p role="status" className="text-sm text-muted-foreground">
            Preencha início e fim para consultar o intervalo.
          </p>
        )}
        {invalid && (
          <p role="alert" className="text-sm text-alarm">
            {events.error?.message}
          </p>
        )}
        <p className="text-xs text-muted-foreground">
          Até 50 registros · mais recentes primeiro · período aplicado ao recebimento do evento
        </p>
      </form>
      <section aria-label="Histórico" aria-busy={ready && events.isFetching}>
        {!ready ? (
          <EmptyState
            title="Escolha o intervalo"
            detail="Informe início e fim nos filtros acima."
          />
        ) : events.isPending ? (
          <LoadingState />
        ) : events.isError ? (
          !invalid && <ErrorState retry={() => void events.refetch()} />
        ) : (
          <EventTable events={events.data} />
        )}
      </section>
    </>
  )
}
