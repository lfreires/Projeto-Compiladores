import type { QueryClient } from '@tanstack/react-query'
import { meOptions, queryKeys } from './queries'
import { subscribeFixtureCommands } from './commandFixtures'
import { sessionRevoked } from './session'

export type LiveStatus = 'connecting' | 'connected' | 'unavailable' | 'fixtures'
const STREAM_EVENTS = ['event', 'state', 'status', 'diag', 'command'] as const

export function connectLive(
  client: QueryClient,
  onStatus: (status: LiveStatus) => void,
  fixtures: boolean,
) {
  if (fixtures) {
    onStatus('fixtures')
    return subscribeFixtureCommands((notice) => {
      void client.invalidateQueries({ queryKey: queryKeys.commands(notice.device_id) })
      void client.invalidateQueries({ queryKey: queryKeys.command(notice.cmd_id) })
      void client.invalidateQueries({ queryKey: queryKeys.device(notice.device_id) })
      void client.invalidateQueries({ queryKey: queryKeys.devices })
      void client.invalidateQueries({ queryKey: ['stats', notice.device_id] })
    })
  }
  onStatus('connecting')
  const source = new EventSource('/api/stream')
  let stopped = false
  let checking = false
  source.onopen = () => {
    onStatus('connected')
    // Uma reconexão pode ter perdido avisos durante a queda.
    void client.invalidateQueries()
  }
  source.onerror = () => {
    if (stopped) return
    onStatus('unavailable')
    if (checking) return
    checking = true
    void client
      .fetchQuery({ ...meOptions(), staleTime: 0 })
      .catch(() => {
        if (sessionRevoked()) source.close()
        else onStatus('unavailable')
      })
      .finally(() => {
        checking = false
      })
  }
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
      if (data.kind === 'event' || data.kind === 'state' || data.kind === 'status')
        void client.invalidateQueries({ queryKey: ['stats', id] })
      if (data.kind === 'command') {
        void client.invalidateQueries({ queryKey: queryKeys.commands(id) })
        if ('cmd_id' in data && typeof data.cmd_id === 'string')
          void client.invalidateQueries({ queryKey: queryKeys.command(data.cmd_id) })
        else void client.invalidateQueries({ queryKey: ['command'] })
      }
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
    stopped = true
    STREAM_EVENTS.forEach((kind) => source.removeEventListener(kind, receive))
    source.close()
  }
}
