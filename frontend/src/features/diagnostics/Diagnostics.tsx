import { useDevice } from '../../api/queries'
import { useDeviceSelection } from '../../app/useDeviceSelection'
import { DeviceSelector } from '../../app/DeviceSelector'
import { PageHeading } from '../../components/PageHeading'
import { LoadingState } from '../../components/LoadingState'
import { ErrorState } from '../../components/ErrorState'
import { EmptyState } from '../../components/EmptyState'
import { GatewayMetrics } from './GatewayMetrics'
import { GatewayIdentity } from './GatewayIdentity'

export function Diagnostics() {
  const { deviceId, devices, onDeviceChange } = useDeviceSelection()
  const device = useDevice(deviceId)
  return (
    <>
      <PageHeading
        title="Diagnóstico"
        description="Saúde do gateway e informações reportadas da conexão."
      >
        <DeviceSelector devices={devices} value={deviceId} onChange={onDeviceChange} />
      </PageHeading>
      {device.isPending ? (
        <LoadingState />
      ) : device.isError ? (
        <ErrorState retry={() => void device.refetch()} />
      ) : (
        <div className="space-y-6" aria-busy={device.isFetching}>
          {device.data.diag ? (
            <GatewayMetrics diag={device.data.diag} />
          ) : (
            <EmptyState
              title="Aguardando diagnóstico"
              detail="O diagnóstico chega a cada 30 segundos. Aguarde o próximo envio do gateway."
            />
          )}
          <GatewayIdentity device={device.data} />
        </div>
      )}
    </>
  )
}
