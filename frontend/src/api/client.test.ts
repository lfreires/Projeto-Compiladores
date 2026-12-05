import { afterEach, describe, expect, it, vi } from 'vitest'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
  vi.resetModules()
})
async function fixtures(scenario: string) {
  vi.stubEnv('VITE_USE_FIXTURES', 'true')
  vi.stubGlobal('window', { location: { search: `?fixture=${scenario}` } })
  const api = await import('./client')
  await api.login('ana', 'exemplo')
  return api
}
describe('modo fixtures', () => {
  it.each([
    ['alarm', 'central-01', true, false, 4],
    ['offline', 'central-01', false, true, 4],
    ['empty', 'central-sim', true, false, 0],
    ['maintenance', 'central-01', true, false, 4],
  ])('reproduz %s sem acessar a rede', async (scenario, id, online, stale, zones) => {
    const fetch = vi.fn()
    vi.stubGlobal('fetch', fetch)
    const api = await fixtures(String(scenario))
    const devices = await api.getDevices()
    expect(devices).toHaveLength(1)
    expect(devices[0]).toMatchObject({ id, online, stale })
    expect(devices[0].zones).toHaveLength(Number(zones))
    expect(await api.getDevice(String(id))).toEqual(devices[0])
    expect(await api.getHealth()).toMatchObject({ status: 'ok', mqtt_connected: true })
    expect(fetch).not.toHaveBeenCalled()
  })
  it('filtra por central, testes e limite', async () => {
    const api = await fixtures('alarm')
    expect(
      await api.getEvents({ device_id: 'central-01', include_test: true, limit: 2 }),
    ).toHaveLength(2)
    const production = await api.getEvents({
      device_id: 'central-01',
      include_test: false,
      limit: 100,
    })
    expect(production).toHaveLength(2)
    expect(production.every((event) => !event.test)).toBe(true)
    expect(await api.getEvents({ device_id: 'central-sim' })).toEqual([])
  })
  it('sinaliza central inexistente e usa alarm como cenário padrão', async () => {
    const api = await fixtures('desconhecido')
    expect(api.fixtureScenario()).toBe('alarm')
    await expect(api.getDevice('ausente')).rejects.toThrow('Central não encontrada')
  })
  it('maintenance inclui falhas filtráveis e protege diag por papel, sem rede', async () => {
    const fetch = vi.fn()
    vi.stubGlobal('fetch', fetch)
    const api = await fixtures('maintenance')
    expect((await api.getDevice('central-01')).diag).toMatchObject({ wifi_rssi: -71 })
    const faults = await api.getEvents({ type: 'fault', include_test: true })
    expect(faults.map((event) => event.fault_active)).toEqual([true, false])
    expect(await api.getEvents({ type: 'fault', zone: 2 })).toHaveLength(1)
    expect(await api.getEvents({ type: 'fault', include_test: false })).toEqual([])
    await api.login('bruno', 'exemplo')
    expect((await api.getDevice('central-01')).diag).toBeNull()
    expect(fetch).not.toHaveBeenCalled()
  })
})
describe('cliente HTTP', () => {
  it('envia filtros e AbortSignal, e codifica o identificador', async () => {
    vi.stubEnv('VITE_USE_FIXTURES', 'false')
    const fetch = vi.fn().mockImplementation(() => Promise.resolve(new Response('[]')))
    vi.stubGlobal('fetch', fetch)
    const api = await import('./client')
    const signal = new AbortController().signal
    await api.getEvents({ device_id: 'central-01', include_test: false, limit: 100 }, signal)
    expect(fetch).toHaveBeenCalledWith(
      '/api/events?include_test=false&limit=100&device_id=central-01',
      expect.objectContaining({ signal }),
    )
    await api.getDevice('central/a')
    expect(fetch).toHaveBeenLastCalledWith('/api/devices/central%2Fa', expect.anything())
  })
  it('não transforma erro HTTP em sucesso e propaga falha de rede', async () => {
    vi.stubEnv('VITE_USE_FIXTURES', 'false')
    const fetch = vi.fn().mockResolvedValue(new Response('', { status: 503 }))
    vi.stubGlobal('fetch', fetch)
    const api = await import('./client')
    await expect(api.getDevices()).rejects.toThrow('HTTP 503')
    fetch.mockRejectedValue(new TypeError('Rede indisponível'))
    await expect(api.getHealth()).rejects.toThrow('Rede indisponível')
  })
})
