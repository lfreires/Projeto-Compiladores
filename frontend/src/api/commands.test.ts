import { afterEach, describe, expect, it, vi } from 'vitest'
import confirmed from '../../../contracts/api/examples/commands/command.confirmed.json'
import { commandAttempt, submitCommandAttempt } from './commandAttempt'
import { ApiError } from './errors'
import type { CommandCreate } from './client'

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
  vi.resetModules()
})
const body: CommandCreate = { cmd_id: confirmed.cmd_id, type: 'ARM', confirm: false }

describe('cliente de comandos', () => {
  it.each([201, 200])('aceita HTTP %i, sem trocar o UUID do pedido', async (status) => {
    vi.stubEnv('VITE_USE_FIXTURES', 'false')
    const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify(confirmed), { status }))
    vi.stubGlobal('fetch', fetch)
    const api = await import('./client')
    expect(await api.createCommand('central/a', body)).toEqual(confirmed)
    expect(fetch).toHaveBeenCalledWith(
      '/api/devices/central%2Fa/commands',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify(body),
        headers: expect.objectContaining({ 'Content-Type': 'application/json' }),
      }),
    )
  })
  it.each([404, 409, 422, 503])(
    'preserva erro tipado HTTP %i e o comando em conflito',
    async (status) => {
      vi.stubEnv('VITE_USE_FIXTURES', 'false')
      vi.stubGlobal(
        'fetch',
        vi.fn().mockResolvedValue(
          new Response(
            JSON.stringify({
              detail: 'Pedido recusado',
              pending_cmd_id: status === 409 ? 'pendente' : null,
            }),
            { status },
          ),
        ),
      )
      const api = await import('./client')
      await expect(api.createCommand('central-01', body)).rejects.toMatchObject({
        name: 'ApiError',
        status,
        pendingCmdId: status === 409 ? 'pendente' : null,
      })
    },
  )
  it('trata 422 com lista de validação, resposta sem JSON e falha de rede', async () => {
    vi.stubEnv('VITE_USE_FIXTURES', 'false')
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(new Response('{"detail":[{"msg":"invalid"}]}', { status: 422 }))
      .mockResolvedValueOnce(new Response('indisponível', { status: 503 }))
      .mockRejectedValueOnce(new TypeError('sem rede'))
    vi.stubGlobal('fetch', fetch)
    const api = await import('./client')
    for (const status of [422, 503, 0])
      await expect(api.createCommand('central-01', body)).rejects.toMatchObject({
        name: 'ApiError',
        status,
      })
  })
  it('consulta histórico limitado e resultado com AbortSignal', async () => {
    vi.stubEnv('VITE_USE_FIXTURES', 'false')
    const fetch = vi.fn().mockResolvedValue(new Response('[]'))
    vi.stubGlobal('fetch', fetch)
    const api = await import('./client')
    const signal = new AbortController().signal
    await api.getCommands('central/a', 5, signal)
    expect(fetch).toHaveBeenLastCalledWith(
      '/api/devices/central%2Fa/commands?limit=5',
      expect.objectContaining({ signal }),
    )
    fetch.mockResolvedValue(new Response(JSON.stringify(confirmed)))
    await api.getCommand('id/a', signal)
    expect(fetch).toHaveBeenLastCalledWith(
      '/api/commands/id%2Fa',
      expect.objectContaining({ signal }),
    )
  })
})

describe('pedido preparado pelo controle', () => {
  it('não prepara nem envia DISARM sem a confirmação explícita', async () => {
    const send = vi.fn()
    expect(() => commandAttempt('central-01', 'DISARM')).toThrow('Confirme')
    await expect(
      submitCommandAttempt({ deviceId: 'central-01', body: { ...body, type: 'DISARM' } }, send),
    ).rejects.toThrow('Confirme')
    expect(send).not.toHaveBeenCalled()
  })
  it('só envia DISARM com confirm true', async () => {
    const attempt = commandAttempt('central-01', 'DISARM', true)
    const send = vi.fn().mockImplementation(async (_id, body) => {
      expect(body).toMatchObject({ type: 'DISARM', confirm: true, password: 'exemplo' })
      return confirmed
    })
    await submitCommandAttempt(attempt, send, 'exemplo')
    expect(send).toHaveBeenCalledWith(
      'central-01',
      expect.objectContaining({ type: 'DISARM', confirm: true }),
    )
  })
  it('reutiliza o mesmo UUID após perda de resposta e gera outro em um novo clique', async () => {
    const attempt = commandAttempt('central-01', 'ARM')
    const send = vi
      .fn()
      .mockRejectedValueOnce(new ApiError(0, 'sem rede'))
      .mockResolvedValueOnce(confirmed)
    await expect(submitCommandAttempt(attempt, send)).rejects.toThrow('sem rede')
    await submitCommandAttempt(attempt, send)
    expect(send.mock.calls[0]).toEqual(send.mock.calls[1])
    expect(commandAttempt('central-01', 'ARM').body.cmd_id).not.toBe(attempt.body.cmd_id)
  })
})

describe('ciclo local em fixtures', () => {
  it.each([
    ['', 'CONFIRMED', null],
    ['refuse', 'REFUSED', 'debug_refused'],
    ['silent', 'NO_RESPONSE', 'gateway_silent'],
  ])(
    'simula %s sem rede e sem alterar o overview durante a pendência',
    async (mode, status, reason) => {
      vi.useFakeTimers()
      vi.stubEnv('VITE_USE_FIXTURES', 'true')
      vi.stubGlobal('window', { location: { search: `?command=${mode}` } })
      const fetch = vi.fn()
      vi.stubGlobal('fetch', fetch)
      const api = await import('./client')
      await api.login('ana', 'exemplo')
      const device = (await api.getDevices())[0]
      const request = {
        ...body,
        cmd_id: crypto.randomUUID(),
        type: 'DISARM' as const,
        confirm: true,
        password: 'exemplo',
      }
      expect(await api.createCommand(device.id, request)).toMatchObject({
        status: 'PENDING',
        terminal: false,
      })
      expect((await api.getDevice(device.id)).central_state).toBe(device.central_state)
      await vi.advanceTimersByTimeAsync(300)
      expect(await api.getCommand(request.cmd_id)).toMatchObject({ status: 'FORWARDED' })
      expect((await api.getDevice(device.id)).central_state).toBe(device.central_state)
      await expect(
        api.createCommand(device.id, { ...request, cmd_id: crypto.randomUUID() }),
      ).rejects.toMatchObject({ status: 409, pendingCmdId: request.cmd_id })
      await vi.advanceTimersByTimeAsync(3_000)
      expect(await api.getCommand(request.cmd_id)).toMatchObject({ status, reason, terminal: true })
      const reported = await api.getDevice(device.id)
      if (status === 'CONFIRMED') {
        expect(reported.central_state).toBe('DESARMADA')
        expect(reported.open_incident).toBeNull()
        expect(reported.zones.every((zone) => zone.state === 'MONITORA' && !zone.al)).toBe(true)
      } else expect(reported.central_state).toBe(device.central_state)
      expect((await api.getCommands(device.id))[0].cmd_id).toBe(request.cmd_id)
      expect(await api.createCommand(device.id, request)).toMatchObject({
        cmd_id: request.cmd_id,
        status,
      })
      expect(fetch).not.toHaveBeenCalled()
    },
  )
  it('impede desarme sem confirmação inclusive em fixtures', async () => {
    vi.stubEnv('VITE_USE_FIXTURES', 'true')
    const api = await import('./client')
    await expect(
      api.createCommand('central-01', { ...body, type: 'DISARM' }),
    ).rejects.toMatchObject({ status: 422 })
  })
})
