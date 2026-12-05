import { Outlet, useSearchParams } from 'react-router'
import { useDevices } from '../api/queries'
import { LoadingState } from '../components/LoadingState'
import { ErrorState } from '../components/ErrorState'
import { EmptyState } from '../components/EmptyState'
import type { DeviceSelection } from './useDeviceSelection'

export function DeviceWorkspace() {
  const [params, setParams] = useSearchParams()
  const selected = params.get('device_id') ?? ''
  const setSelected = (id: string) =>
    setParams((previous) => {
      const next = new URLSearchParams(previous)
      next.set('device_id', id)
      return next
    })
  const devices = useDevices()
  const deviceId =
    devices.data?.find((device) => device.id === selected)?.id ?? devices.data?.[0]?.id ?? ''
  if (devices.isPending) return <LoadingState />
  if (devices.isError) return <ErrorState retry={() => void devices.refetch()} />
  if (!devices.data.length)
    return (
      <EmptyState
        title="Nenhuma central cadastrada"
        detail="As centrais aparecerão após o primeiro contato com o servidor."
      />
    )
  return (
    <Outlet
      context={
        { deviceId, devices: devices.data, onDeviceChange: setSelected } satisfies DeviceSelection
      }
    />
  )
}
