import { afterEach, expect, it, vi } from 'vitest'
import forwarded from '../../../contracts/api/examples/commands/command.forwarded.json'
import confirmed from '../../../contracts/api/examples/commands/command.confirmed.json'

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
  vi.resetModules()
})

it('rebusca a cada 2 segundos sem SSE e para no resultado terminal', async () => {
  vi.useFakeTimers()
  vi.stubGlobal('window', {})
  vi.stubEnv('VITE_USE_FIXTURES', 'false')
  const fetch = vi
    .fn()
    .mockImplementationOnce(async () => new Response(JSON.stringify(forwarded)))
    .mockImplementation(async () => new Response(JSON.stringify(confirmed)))
  vi.stubGlobal('fetch', fetch)
  const { QueryClient, QueryObserver } = await import('@tanstack/react-query')
  const { commandOptions } = await import('./queries')
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const observer = new QueryObserver(client, commandOptions(forwarded.cmd_id))
  const unsubscribe = observer.subscribe(() => {})
  await vi.advanceTimersByTimeAsync(0)
  expect(observer.getCurrentResult().data?.status).toBe('FORWARDED')
  await vi.advanceTimersByTimeAsync(1_999)
  expect(fetch).toHaveBeenCalledTimes(1)
  await vi.advanceTimersByTimeAsync(1)
  expect(observer.getCurrentResult().data?.status).toBe('CONFIRMED')
  await vi.advanceTimersByTimeAsync(6_000)
  expect(fetch).toHaveBeenCalledTimes(2)
  unsubscribe()
  client.clear()
})

it.each([
  ['padrão', 0, 2],
  ['padrão', 401, 1],
  ['padrão', 503, 2],
  ['auditoria', 0, 2],
  ['auditoria', 401, 1],
  ['auditoria', 503, 2],
] as const)(
  'consulta %s com status %s executa %s tentativa(s)',
  async (scope, status, attempts) => {
    vi.stubEnv('VITE_USE_FIXTURES', 'false')
    const fetch = vi.fn().mockImplementation(async () => {
      if (status === 0) throw new TypeError('Sem rede')
      return new Response('{}', { status })
    })
    vi.stubGlobal('fetch', fetch)
    const { QueryClient } = await import('@tanstack/react-query')
    const { queryDefaults } = await import('./queryDefaults')
    const { getDevices } = await import('./client')
    const { auditOptions } = await import('./queries')
    const client = new QueryClient({
      defaultOptions: {
        queries: {
          ...queryDefaults,
          retry: scope === 'padrão' ? queryDefaults.retry : false,
          retryDelay: 0,
        },
      },
    })
    try {
      const query =
        scope === 'auditoria'
          ? client.fetchQuery(auditOptions())
          : client.fetchQuery({ queryKey: ['devices'], queryFn: () => getDevices() })
      await expect(query).rejects.toMatchObject({ status })
      expect(fetch).toHaveBeenCalledTimes(attempts)
    } finally {
      client.clear()
    }
  },
)
