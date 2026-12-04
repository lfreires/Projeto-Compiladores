import { useState } from 'react'
import { useEvents } from '../../api/queries'
import { DeviceSelector } from '../../app/DeviceSelector'
import { useDeviceSelection } from '../../app/useDeviceSelection'
import { LoadingState } from '../../components/LoadingState'
import { ErrorState } from '../../components/ErrorState'
import { PageHeading } from '../../components/PageHeading'
import { EventTable } from './EventTable'

export function History() {
  const { deviceId, devices, onDeviceChange } = useDeviceSelection()
  const [includeTest, setIncludeTest] = useState(true)
  const events = useEvents({ device_id: deviceId, include_test: includeTest, limit: 100 })

  return (
    <>
      <PageHeading
        title="Histórico de eventos"
        description="Acompanhe os registros recebidos da central."
      >
        <DeviceSelector devices={devices} value={deviceId} onChange={onDeviceChange} />
      </PageHeading>
      <section aria-label="Histórico">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-muted-foreground">
            Até 100 registros · mais recentes primeiro
          </p>
          <label className="flex min-h-11 cursor-pointer items-center gap-3 rounded-lg border bg-card px-4 text-sm">
            <input
              type="checkbox"
              checked={includeTest}
              onChange={(event) => setIncludeTest(event.target.checked)}
              className="size-4 accent-primary"
            />
            Incluir testes
          </label>
        </div>
        {events.isPending ? (
          <LoadingState />
        ) : events.isError ? (
          <ErrorState retry={() => void events.refetch()} />
        ) : (
          <EventTable events={events.data} />
        )}
      </section>
    </>
  )
}
