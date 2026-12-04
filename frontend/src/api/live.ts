import type { QueryClient } from '@tanstack/react-query'
import { queryKeys } from './queries'

export type LiveStatus = 'connecting' | 'connected' | 'unavailable' | 'fixtures'
const STREAM_EVENTS = ['event', 'state', 'status', 'diag'] as const

export function connectLive(
  client: QueryClient,
  onStatus: (status: LiveStatus) => void,
  fixtures: boolean,
) {
  if (fixtures) {
    onStatus('fixtures')
    return () => {}
  }
  onStatus('connecting')
  const source = new EventSource('/api/stream')
  source.onopen = () => {
    onStatus('connected')
    // Uma reconexão pode ter perdido avisos durante a queda.
    void client.invalidateQueries()
  }
  source.onerror = () => onStatus('unavailable')
  const receive = (message: MessageEvent<string>) => {
    try {
      const data: unknown = JSON.parse(message.data)
      if (
        !data ||
        typeof data !== 'object' ||
        !('device_id' in data) ||
        typeof data.device_id !== 'string' ||
        !('kind' in data) ||
        !STREAM_EVENTS.some((kind) => kind === data.kind)
      ) {
        console.warn('Aviso de tempo real inválido.')
        return
      }
      const id = data.device_id
      void client.invalidateQueries({ queryKey: queryKeys.device(id) })
      void client.invalidateQueries({ queryKey: queryKeys.devices })
      void client.invalidateQueries({
        predicate: (query) =>
          (query.queryKey[0] === 'events' || query.queryKey[0] === 'incidents') &&
          (query.queryKey[1] === id || query.queryKey[1] === null),
      })
    } catch (error) {
      console.warn('Não foi possível ler o aviso de tempo real.', error)
    }
  }
  STREAM_EVENTS.forEach((kind) => source.addEventListener(kind, receive))
  return () => {
    STREAM_EVENTS.forEach((kind) => source.removeEventListener(kind, receive))
    source.close()
  }
}
