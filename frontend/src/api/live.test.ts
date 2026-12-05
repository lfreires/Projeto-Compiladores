import { afterEach, describe, expect, it, vi } from 'vitest'
import { QueryClient } from '@tanstack/react-query'
import { connectLive } from './live'
import { bindSessionCache, resumeSession, sessionRevoked } from './session'

class Stream extends EventTarget {
  static current: Stream
  onopen: (() => void) | null = null
  onerror: (() => void) | null = null
  close = vi.fn()
  constructor(public url: string) {
    super()
    Stream.current = this
  }
  send(type: string, data: string) {
    this.dispatchEvent(new MessageEvent(type, { data }))
  }
}
afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  resumeSession()
})
describe('tempo real', () => {
  it.each(['event', 'state', 'status'])(
    'aviso %s invalida estatísticas de todos os filtros da central',
    (kind) => {
      vi.stubGlobal('EventSource', Stream)
      const client = new QueryClient()
      const keys = [
        ['stats', 'central-01', { zone: 1, include_test: false }],
        ['stats', 'central-01', { zone: 2, include_test: true }],
        ['stats', 'outra', {}],
      ]
      keys.forEach((key) => client.setQueryData(key, {}))
      const stop = connectLive(client, vi.fn(), false)
      Stream.current.send(kind, JSON.stringify({ kind, device_id: 'central-01' }))
      expect(keys.map((key) => client.getQueryState(key)?.isInvalidated)).toEqual([
        true,
        true,
        false,
      ])
      stop()
      client.clear()
    },
  )
  it('não abre SSE em fixtures', () => {
    const source = vi.fn()
    vi.stubGlobal('EventSource', source)
    const status = vi.fn()
    const client = new QueryClient()
    connectLive(client, status, true)()
    expect(status).toHaveBeenCalledWith('fixtures')
    expect(source).not.toHaveBeenCalled()
    client.clear()
  })
  it.each(['event', 'state', 'status', 'diag'])(
    'aviso %s invalida apenas consultas relacionadas',
    (type) => {
      vi.stubGlobal('EventSource', Stream)
      const client = new QueryClient()
      const keys = [
        ['devices'],
        ['device', 'central-01'],
        ['events', 'central-01', { limit: 10 }],
        ['events', 'central-01', { limit: 100 }],
        ['incidents', 'central-01'],
        ['events', null],
        ['device', 'outra'],
        ['events', 'outra'],
      ]
      keys.forEach((key) => client.setQueryData(key, []))
      const stop = connectLive(client, vi.fn(), false)
      expect(Stream.current.url).toBe('/api/stream')
      Stream.current.send(type, JSON.stringify({ kind: type, device_id: 'central-01' }))
      keys.forEach((key, index) => expect(client.getQueryState(key)?.isInvalidated).toBe(index < 6))
      stop()
      expect(Stream.current.close).toHaveBeenCalledOnce()
      client.clear()
    },
  )
  it('indica queda e reconexão, recupera dados e remove listeners', () => {
    vi.stubGlobal('EventSource', Stream)
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{}')))
    const client = new QueryClient()
    const invalidate = vi.spyOn(client, 'invalidateQueries')
    const status = vi.fn()
    const stop = connectLive(client, status, false)
    Stream.current.onerror?.()
    expect(status).toHaveBeenLastCalledWith('unavailable')
    Stream.current.onopen?.()
    expect(status).toHaveBeenLastCalledWith('connected')
    expect(invalidate).toHaveBeenCalledWith()
    stop()
    invalidate.mockClear()
    Stream.current.send('event', '{"kind":"event","device_id":"central-01"}')
    expect(invalidate).not.toHaveBeenCalled()
    client.clear()
  })
  it('consulta a sessão ao cair o SSE, revoga o acesso em 401 e fecha o stream', async () => {
    vi.stubGlobal('EventSource', Stream)
    const fetch = vi
      .fn()
      .mockResolvedValue(new Response('{"detail":"não autenticado"}', { status: 401 }))
    vi.stubGlobal('fetch', fetch)
    const client = new QueryClient()
    const unbind = bindSessionCache(client)
    client.setQueryData(['devices'], [{ id: 'central-01' }])
    const stop = connectLive(client, vi.fn(), false)
    Stream.current.onerror?.()
    await vi.waitFor(() => expect(sessionRevoked()).toBe(true))
    expect(fetch).toHaveBeenCalledWith(
      '/api/auth/me',
      expect.objectContaining({ credentials: 'same-origin' }),
    )
    expect(client.getQueryCache().getAll()).toHaveLength(0)
    await vi.waitFor(() => expect(Stream.current.close).toHaveBeenCalled())
    stop()
    unbind()
  })
  it('command invalida histórico e resultado daquele pedido, sem afetar outras centrais', () => {
    vi.stubGlobal('EventSource', Stream)
    const client = new QueryClient()
    const keys = [
      ['commands', 'central-01', 5],
      ['command', 'pedido'],
      ['commands', 'outra', 5],
      ['command', 'outro'],
    ]
    keys.forEach((key) => client.setQueryData(key, []))
    const stop = connectLive(client, vi.fn(), false)
    Stream.current.send(
      'command',
      JSON.stringify({ kind: 'command', device_id: 'central-01', cmd_id: 'pedido' }),
    )
    keys.forEach((key, index) => expect(client.getQueryState(key)?.isInvalidated).toBe(index < 2))
    stop()
    client.clear()
  })
  it('registra avisos inválidos sem derrubar a conexão', () => {
    vi.stubGlobal('EventSource', Stream)
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    const client = new QueryClient()
    const invalidate = vi.spyOn(client, 'invalidateQueries')
    const stop = connectLive(client, vi.fn(), false)
    Stream.current.send('event', '{inválido')
    Stream.current.send('event', '{"device_id":42}')
    expect(warn).toHaveBeenCalledTimes(2)
    expect(invalidate).not.toHaveBeenCalled()
    stop()
    client.clear()
  })
})
