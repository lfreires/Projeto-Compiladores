import { useState } from 'react'
import { ApiError, USE_FIXTURES } from '../../api/client'
import { useStats } from '../../api/queries'
import { useDeviceSelection } from '../../app/useDeviceSelection'
import { DeviceSelector } from '../../app/DeviceSelector'
import { PageHeading } from '../../components/PageHeading'
import { PeriodFields, type RangeSelection } from '../../components/PeriodFields'
import { IncludeTests } from '../../components/IncludeTests'
import { ZoneFilter } from '../../components/ZoneFilter'
import { LoadingState } from '../../components/LoadingState'
import { ErrorState } from '../../components/ErrorState'
import { EmptyState } from '../../components/EmptyState'
import { relativePeriod } from '../../lib/period'
import { dateTime } from '../../lib/format'
import { StatsSummary } from './StatsSummary'
import { HiddenTestsNotice } from './HiddenTestsNotice'
import { TriggerChart } from './TriggerChart'
import { ZoneStatsTable } from './ZoneStatsTable'

export function Statistics() {
  const { deviceId, devices, onDeviceChange } = useDeviceSelection()
  const [zone, setZone] = useState<number | undefined>()
  const [includeTest, setIncludeTest] = useState(false)
  const [range, setRange] = useState<RangeSelection>({ period: '7d' })
  const ready = range.period !== 'custom' || Boolean(range.start && range.end)
  const stats = useStats(
    { device_id: deviceId, zone, include_test: includeTest, start: range.start, end: range.end },
    relativePeriod(range.period),
    ready,
  )
  const invalid = stats.error instanceof ApiError && stats.error.status === 422
  return (
    <>
      <PageHeading
        title="Estatísticas"
        description="Disparos, degradação e disponibilidade da central no período."
      >
        <DeviceSelector devices={devices} value={deviceId} onChange={onDeviceChange} />
      </PageHeading>
      <form
        aria-label="Filtros das estatísticas"
        className="panel space-y-4"
        onSubmit={(event) => event.preventDefault()}
      >
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <ZoneFilter value={zone} onChange={setZone} />
          <PeriodFields value={range} onChange={setRange} />
          <IncludeTests checked={includeTest} onChange={setIncludeTest} />
        </div>
        {!ready && (
          <p role="status" className="text-sm text-muted-foreground">
            Preencha início e fim para consultar o intervalo.
          </p>
        )}
        {invalid && (
          <p role="alert" className="text-sm text-alarm">
            {stats.error?.message}
          </p>
        )}
      </form>
      {!ready ? (
        <EmptyState title="Escolha o intervalo" detail="Informe início e fim nos filtros acima." />
      ) : stats.isPending ? (
        <LoadingState />
      ) : stats.isError ? (
        !invalid && (
          <ErrorState
            message="Não foi possível carregar as estatísticas."
            retry={() => void stats.refetch()}
          />
        )
      ) : (
        <div className="space-y-6" aria-busy={stats.isFetching}>
          <p className="text-xs text-muted-foreground">
            {USE_FIXTURES ? 'Exemplo com período fixo' : 'Período consultado'}:{' '}
            {dateTime(stats.data.start)} a {dateTime(stats.data.end)} ·{' '}
            {stats.data.zone ? `Zona ${stats.data.zone}` : 'Todas as zonas'}
            {stats.data.include_test ? ' · Inclui testes' : ' · Sem testes'}
          </p>
          <HiddenTestsNotice stats={stats.data} onInclude={() => setIncludeTest(true)} />
          <StatsSummary stats={stats.data} />
          {stats.data.triggers === 0 && (
            <EmptyState
              title="Nenhum disparo no período"
              detail="Os tempos e as zonas abaixo continuam mostrando os dados disponíveis."
            />
          )}
          <TriggerChart stats={stats.data} />
          <ZoneStatsTable stats={stats.data} />
        </div>
      )}
    </>
  )
}
