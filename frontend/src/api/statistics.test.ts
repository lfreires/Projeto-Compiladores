import { QueryClient } from '@tanstack/react-query'
import { afterEach, describe, expect, it, vi } from 'vitest'
import week from '../../../contracts/api/examples/stats/stats.week.json'
import zone from '../../../contracts/api/examples/stats/stats.zone.json'
import onlyTest from '../../../contracts/api/examples/stats/stats.only_test.json'
import events from '../../../contracts/api/examples/events.list.json'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
  vi.resetModules()
  vi.useRealTimers()
})
async function fixtureApi() {
  vi.stubEnv('VITE_USE_FIXTURES', 'true')
  vi.stubGlobal('window', { location: { search: '' } })
  vi.stubGlobal('fetch', vi.fn())
  const api = await import('./client')
  await api.login('bruno', 'exemplo')
  return api
}
describe('API v0.4', () => {
  it('envia todos os filtros, preserva o fuso, o signal e exclui testes nas estatísticas por padrão', async () => {
    vi.stubEnv('VITE_USE_FIXTURES', 'false')
    const fetch = vi.fn().mockImplementation(async () => new Response(JSON.stringify(week)))
    vi.stubGlobal('fetch', fetch)
    const api = await import('./client')
    const signal = new AbortController().signal
    const period = { start: '2026-12-01T10:00:00-03:00', end: '2026-12-02T10:00:00-03:00' }
    await api.getStats({ device_id: 'central/a', zone: 2, ...period }, signal)
    const statsUrl = new URL(fetch.mock.calls[0][0], 'http://test')
    expect(Object.fromEntries(statsUrl.searchParams)).toEqual({
      device_id: 'central/a',
      zone: '2',
      include_test: 'false',
      ...period,
    })
    expect(fetch.mock.calls[0][1]).toMatchObject({ signal, credentials: 'same-origin' })
    await api.getEvents(
      { device_id: 'central/a', zone: 2, type: 'fault', include_test: false, limit: 50, ...period },
      signal,
    )
    const historyUrl = new URL(fetch.mock.calls[1][0], 'http://test')
    expect(Object.fromEntries(historyUrl.searchParams)).toEqual({
      device_id: 'central/a',
      zone: '2',
      type: 'fault',
      include_test: 'false',
      limit: '50',
      ...period,
    })
  })
  it('propaga 422 tipado com a mensagem do formulário', async () => {
    vi.stubEnv('VITE_USE_FIXTURES', 'false')
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue(
          new Response('{"detail":"start precisa ser antes de end"}', { status: 422 }),
        ),
    )
    const api = await import('./client')
    await expect(api.getStats({ device_id: 'central-01' })).rejects.toMatchObject({
      status: 422,
      message: 'start precisa ser antes de end',
    })
  })
  it('chaves incluem central, zona, período, testes e todos os filtros do histórico', async () => {
    const { queryKeys } = await import('./queries')
    const params = {
      device_id: 'central-01',
      include_test: false,
      start: '2026-12-01T00:00:00Z',
      end: '2026-12-02T00:00:00Z',
    }
    const base = queryKeys.stats(params)
    for (const change of [
      { device_id: 'outra' },
      { zone: 1 },
      { include_test: true },
      { start: '2026-11-01T00:00:00Z' },
      { end: '2026-12-03T00:00:00Z' },
    ])
      expect(queryKeys.stats({ ...params, ...change })).not.toEqual(base)
    expect(queryKeys.stats(params, '24h')).not.toEqual(queryKeys.stats(params, '7d'))
    expect(queryKeys.events({ ...params, zone: 1, type: 'fault', limit: 50 })[2]).toEqual({
      ...params,
      zone: 1,
      type: 'fault',
      limit: 50,
    })
  })
  it('rebusca uma janela móvel após invalidação e inclui o instante do novo aviso', async () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-05T15:00:00Z'))
    vi.stubEnv('VITE_USE_FIXTURES', 'false')
    const fetch = vi.fn().mockImplementation(async () => new Response(JSON.stringify(week)))
    vi.stubGlobal('fetch', fetch)
    const { statsOptions, queryKeys } = await import('./queries')
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const params = { device_id: 'central-01', include_test: true }
    await client.fetchQuery(statsOptions(params, '24h'))
    vi.setSystemTime(new Date('2026-12-05T15:00:00.750Z'))
    await client.invalidateQueries({ queryKey: queryKeys.stats(params, '24h') })
    await client.fetchQuery(statsOptions(params, '24h'))
    const bounds = fetch.mock.calls.map((call) => new URL(call[0], 'http://test').searchParams)
    expect(Date.parse(bounds[1].get('end')!)).toBe(Date.parse('2026-12-05T15:00:00.750Z'))
    expect(Date.parse(bounds[1].get('end')!)).toBeGreaterThan(
      Date.parse('2026-12-05T15:00:00.500Z'),
    )
    expect(Date.parse(bounds[1].get('end')!) - Date.parse(bounds[1].get('start')!)).toBe(86_400_000)
    expect(Date.parse(bounds[1].get('end')!)).toBeGreaterThan(Date.parse(bounds[0].get('end')!))
    client.clear()
  })
})
describe('fixtures de histórico e estatísticas', () => {
  it('retorna os números dos exemplos sem recalcular, inclusive para morador sem rede', async () => {
    const api = await fixtureApi()
    expect(await api.getStats({ device_id: 'central-01' })).toEqual(week)
    expect(await api.getStats({ device_id: 'central-01', zone: 1 })).toEqual(zone)
    expect(
      await api.getStats({
        device_id: 'central-01',
        start: onlyTest.start,
        end: onlyTest.end,
        include_test: false,
      }),
    ).toEqual(onlyTest)
    expect(
      await api.getStats({
        device_id: 'central-01',
        start: onlyTest.start,
        end: onlyTest.end,
        include_test: true,
      }),
    ).toEqual(week)
    expect(fetch).not.toHaveBeenCalled()
  })
  it('filtra histórico por received_at em intervalo fechado à esquerda e aberto à direita', async () => {
    const api = await fixtureApi()
    const found = await api.getEvents({
      device_id: 'central-01',
      zone: 1,
      type: 'zone_state_changed',
      start: events[1].received_at,
      end: events[0].received_at,
      include_test: true,
      limit: 50,
    })
    expect(found).toEqual([events[1]])
    expect(await api.getEvents({ zone: 1, include_test: false })).toEqual([])
    expect((await api.getEvents({ type: 'device_offline' })).map((event) => event.id)).toEqual([39])
    expect(await api.getEvents({ end: events[1].received_at, zone: 1 })).toEqual([])
  })
  it('sinaliza período inválido e central inexistente', async () => {
    const api = await fixtureApi()
    await expect(api.getStats({ device_id: 'ausente' })).rejects.toMatchObject({ status: 404 })
    for (const period of [
      { start: week.end, end: week.start },
      { start: '2020-01-01T00:00:00Z', end: week.end },
      { start: '2026-01-01T00:00:00' },
    ])
      await expect(api.getStats({ device_id: 'central-01', ...period })).rejects.toMatchObject({
        status: 422,
      })
  })
})
