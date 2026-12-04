import { Link, useLocation } from 'react-router'
import { ArrowUpRight } from 'lucide-react'
import { useCommands, useDevice, useEvents } from '../../api/queries'
import { DeviceSelector } from '../../app/DeviceSelector'
import { useDeviceSelection } from '../../app/useDeviceSelection'
import { LoadingState } from '../../components/LoadingState'
import { ErrorState } from '../../components/ErrorState'
import { PageHeading } from '../../components/PageHeading'
import { CentralCard } from './CentralCard'
import { IncidentBanner } from './IncidentBanner'
import { ZoneGrid } from './ZoneGrid'
import { EventTable } from '../history/EventTable'
import { CommandControls } from './CommandControls'
import { CommandHistory } from './CommandHistory'

export function Dashboard() {
  const { deviceId, devices, onDeviceChange } = useDeviceSelection()
  const device = useDevice(deviceId)
  const commands = useCommands(deviceId)
  const events = useEvents({ device_id: deviceId, limit: 10, include_test: true })
  const location = useLocation()

  return (
    <>
      <PageHeading
        title="Painel da central"
        description="Estado reportado, cobertura e atividade recente."
      >
        <DeviceSelector devices={devices} value={deviceId} onChange={onDeviceChange} />
      </PageHeading>
      <div className="space-y-7">
        {device.isPending ? (
          <LoadingState />
        ) : device.isError ? (
          <ErrorState retry={() => void device.refetch()} />
        ) : (
          <>
            <CentralCard device={device.data}>
              <CommandControls
                key={deviceId}
                device={device.data}
                pending={commands.data?.find((command) => !command.terminal)}
                commandsReady={commands.isSuccess}
              />
            </CentralCard>
            {device.data.open_incident && <IncidentBanner incident={device.data.open_incident} />}
            <ZoneGrid device={device.data} />
          </>
        )}
        <section aria-label="Últimos comandos">
          <h2 className="section-title mb-4">Últimos comandos</h2>
          {commands.isPending ? (
            <LoadingState />
          ) : commands.isError ? (
            <ErrorState
              message="Não foi possível carregar os comandos."
              retry={() => void commands.refetch()}
            />
          ) : (
            <CommandHistory commands={commands.data} />
          )}
        </section>
        <section aria-label="Eventos recentes">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <h2 className="section-title">Eventos recentes</h2>
            <Link
              className="inline-flex min-h-11 items-center gap-1 text-sm text-primary underline-offset-4 hover:underline"
              to={`/historico${location.search}`}
            >
              Ver histórico <ArrowUpRight size={16} aria-hidden="true" />
            </Link>
          </div>
          {events.isPending ? (
            <LoadingState />
          ) : events.isError ? (
            <ErrorState retry={() => void events.refetch()} />
          ) : (
            <EventTable events={events.data} />
          )}
        </section>
      </div>
    </>
  )
}
