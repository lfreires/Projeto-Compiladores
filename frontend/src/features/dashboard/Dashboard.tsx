import { Link, useLocation, useOutletContext } from 'react-router'
import { ArrowUpRight } from 'lucide-react'
import { useDevice, useEvents } from '../../api/queries'
import { LoadingState } from '../../components/LoadingState'
import { ErrorState } from '../../components/ErrorState'
import { CentralCard } from './CentralCard'
import { IncidentBanner } from './IncidentBanner'
import { ZoneGrid } from './ZoneGrid'
import { EventTable } from '../history/EventTable'

export function Dashboard() {
  const { deviceId } = useOutletContext<{ deviceId: string }>()
  const device = useDevice(deviceId)
  const events = useEvents({ device_id: deviceId, limit: 10, include_test: true })
  const location = useLocation()
  return <div className="space-y-7">
    {device.isPending ? <LoadingState /> : device.isError ? <ErrorState retry={() => void device.refetch()} /> : <><CentralCard device={device.data} />{device.data.open_incident && <IncidentBanner incident={device.data.open_incident} />}<ZoneGrid device={device.data} /></>}
    <section aria-label="Eventos recentes"><div className="mb-4 flex flex-wrap items-center justify-between gap-3"><h2 className="section-title">Eventos recentes</h2><Link className="inline-flex min-h-11 items-center gap-1 text-sm text-primary underline-offset-4 hover:underline" to={`/historico${location.search}`}>Ver histórico <ArrowUpRight size={16} aria-hidden="true" /></Link></div>{events.isPending ? <LoadingState /> : events.isError ? <ErrorState retry={() => void events.refetch()} /> : <EventTable events={events.data} />}</section>
  </div>
}
