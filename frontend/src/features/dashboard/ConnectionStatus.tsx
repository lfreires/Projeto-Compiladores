import { Radio, Server, FlaskConical } from 'lucide-react'
import type { LiveStatus } from '../../api/live'
import { useHealth } from '../../api/queries'
import { Skeleton } from '../../components/ui/skeleton'

const liveLabels: Record<LiveStatus, string> = {
  connecting: 'Conectando ao tempo real',
  connected: 'Tempo real conectado',
  unavailable: 'Tempo real indisponível',
  fixtures: 'Modo de demonstração · dados de teste',
}
export function ConnectionStatus({ live }: { live: LiveStatus }) {
  const health = useHealth()
  const healthy = health.data?.status === 'ok' && health.data?.mqtt_connected === true
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-3 text-xs" aria-live="polite">
      <span
        className={`inline-flex items-center gap-2 ${live === 'connected' ? 'text-primary' : 'text-muted-foreground'}`}
      >
        {live === 'fixtures' ? (
          <FlaskConical size={15} aria-hidden="true" />
        ) : (
          <Radio size={15} aria-hidden="true" />
        )}
        {liveLabels[live]}
      </span>
      {health.isPending ? (
        <Skeleton className="h-4 w-44" />
      ) : health.isError ? (
        <span role="alert" className="flex flex-wrap items-center gap-2">
          <Server size={15} aria-hidden="true" />
          Servidor indisponível{' '}
          <button className="min-h-11 underline" onClick={() => void health.refetch()}>
            Tentar novamente
          </button>
        </span>
      ) : !health.data || Object.keys(health.data).length === 0 ? (
        <span>Saúde do servidor não informada</span>
      ) : (
        <span className="inline-flex items-center gap-2">
          <Server size={15} aria-hidden="true" />
          {live === 'fixtures'
            ? 'Servidor simulado'
            : healthy
              ? 'Servidor e broker conectados'
              : 'Servidor ou broker indisponível'}
        </span>
      )}
    </div>
  )
}
