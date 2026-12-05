import { QueryClient, MutationObserver } from '@tanstack/react-query'
import { afterEach, describe, expect, it, vi } from 'vitest'
import admin from '../../../contracts/api/examples/auth/me.admin.json'
import audit from '../../../contracts/api/examples/auth/audit.list.json'
import confirmed from '../../../contracts/api/examples/commands/command.confirmed.json'
import { loginErrorMessage, loginPath, safeNext, waitMessage } from '../lib/auth'
import { commandErrorMessage } from '../lib/commands'
import { auditActionLabel } from '../lib/domain'
import { ApiError } from './errors'
import { commandAttempt, submitCommandAttempt } from './commandAttempt'
import { navigationFor } from '../app/navigation'
import { readFileSync, readdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
  vi.resetModules()
  vi.restoreAllMocks()
})

async function fixtureApi(search = '') {
  vi.stubEnv('VITE_USE_FIXTURES', 'true')
  vi.stubGlobal('window', { location: { search } })
  vi.stubGlobal('fetch', vi.fn())
  vi.stubGlobal('EventSource', vi.fn())
  return import('./client')
}

describe('autenticação por cookie', () => {
  it('envia login e logout com a mesma origem e não guarda credenciais em mutações', async () => {
    vi.stubEnv('VITE_USE_FIXTURES', 'false')
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(new Response(JSON.stringify(admin)))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
    vi.stubGlobal('fetch', fetch)
    const api = await import('./client')
    expect(await api.login('ana', 'exemplo')).toEqual(admin)
    await api.logout()
    expect(fetch.mock.calls[0]).toEqual([
      '/api/auth/login',
      expect.objectContaining({
        credentials: 'same-origin',
        method: 'POST',
        body: JSON.stringify({ username: 'ana', password: 'exemplo' }),
      }),
    ])
    expect(fetch.mock.calls[1]).toEqual([
      '/api/auth/logout',
      expect.objectContaining({ credentials: 'same-origin', method: 'POST' }),
    ])
  })
  it('401 global revoga a sessão, cancela consultas e limpa todo o cache, inclusive mutações', async () => {
    vi.stubEnv('VITE_USE_FIXTURES', 'false')
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{}', { status: 401 })))
    const session = await import('./session')
    const api = await import('./client')
    const client = new QueryClient()
    const stop = session.bindSessionCache(client)
    client.setQueryData(['me'], admin)
    client.setQueryData(['devices'], [{ id: 'central-01' }])
    client.getMutationCache().build(client, { mutationFn: async () => null })
    await expect(api.getDevices()).rejects.toMatchObject({ status: 401 })
    expect(session.sessionRevoked()).toBe(true)
    expect(client.getQueryCache().getAll()).toHaveLength(0)
    expect(client.getMutationCache().getAll()).toHaveLength(0)
    expect(loginPath('/historico?include_test=false')).toBe(
      '/login?next=%2Fhistorico%3Finclude_test%3Dfalse',
    )
    stop()
  })
  it('401 do login não encerra uma sessão e não apaga o cache', async () => {
    vi.stubEnv('VITE_USE_FIXTURES', 'false')
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response('{"detail":"ignorado"}', { status: 401 })),
    )
    const session = await import('./session')
    const api = await import('./client')
    const client = new QueryClient()
    const stop = session.bindSessionCache(client)
    client.setQueryData(['me'], admin)
    await expect(api.login('inexistente', 'errada')).rejects.toMatchObject({ status: 401 })
    expect(session.sessionRevoked()).toBe(false)
    expect(client.getQueryData(['me'])).toEqual(admin)
    stop()
    client.clear()
  })
  it('uma resposta 401 atrasada da sessão anterior não encerra o novo login', async () => {
    const session = await import('./session')
    const generation = session.sessionGeneration()
    session.resumeSession()
    session.expireSession(generation)
    expect(session.sessionRevoked()).toBe(false)
  })
  it('Sair executa o logout e limpa consultas e mutações antes de permitir voltar', async () => {
    const api = await fixtureApi()
    await api.login('ana', 'exemplo')
    const session = await import('./session')
    session.resumeSession()
    const { logoutOptions } = await import('./queries')
    const client = new QueryClient()
    const stop = session.bindSessionCache(client)
    client.setQueryData(['me'], admin)
    client.setQueryData(['audit', 50], audit)
    const observer = new MutationObserver(client, logoutOptions())
    await observer.mutate(undefined)
    expect(client.getQueryCache().getAll()).toHaveLength(0)
    expect(client.getMutationCache().getAll()).toHaveLength(0)
    expect(session.sessionRevoked()).toBe(true)
    await expect(api.getMe()).rejects.toMatchObject({ status: 401 })
    stop()
  })
  it.each([403, 422, 429])('preserva HTTP %s e retry_after_s tipados', async (status) => {
    vi.stubEnv('VITE_USE_FIXTURES', 'false')
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue(
          new Response(JSON.stringify({ detail: 'recusado', retry_after_s: 840 }), { status }),
        ),
    )
    const api = await import('./client')
    await expect(api.login('ana', 'errada')).rejects.toMatchObject({ status, retryAfterS: 840 })
  })
})

describe('fixtures autenticadas', () => {
  it('exige sessão, usa os exemplos dos dois papéis, restringe auditoria e limpa a sessão ao sair sem rede', async () => {
    const api = await fixtureApi()
    await expect(api.getDevices()).rejects.toMatchObject({ status: 401 })
    await expect(api.login('ana', 'errada')).rejects.toMatchObject({ status: 401 })
    expect((await api.login('qualquer', 'exemplo')).role).toBe('admin')
    expect(await api.getMe()).toEqual(admin)
    expect(await api.getAudit(2)).toEqual(audit.slice(0, 2))
    expect((await api.getDevices())[0].diag).not.toBeNull()
    await api.logout()
    await expect(api.getMe()).rejects.toMatchObject({ status: 401 })
    expect((await api.login('bruno', 'exemplo')).role).toBe('morador')
    expect((await api.getDevices())[0].diag).toBeNull()
    await expect(api.getAudit()).rejects.toMatchObject({ status: 403 })
    expect(fetch).not.toHaveBeenCalled()
    expect(EventSource).not.toHaveBeenCalled()
  })
  it('login bloqueado retorna 429 com minutos de espera', async () => {
    const api = await fixtureApi('?login=blocked')
    await expect(api.login('ana', 'exemplo')).rejects.toMatchObject({
      status: 429,
      retryAfterS: 840,
    })
    expect(loginErrorMessage(new ApiError(429, 'erro', null, 840))).toContain('14 minutos')
  })
  it('desarme sem senha ou com senha errada não cria comando; senha certa registra o usuário', async () => {
    const api = await fixtureApi()
    await api.login('ana', 'exemplo')
    const before = await api.getCommands('central-01')
    const attempt = commandAttempt('central-01', 'DISARM', true)
    await expect(api.createCommand('central-01', attempt.body)).rejects.toMatchObject({
      status: 422,
    })
    await expect(
      api.createCommand('central-01', { ...attempt.body, password: 'errada' }),
    ).rejects.toMatchObject({ status: 403 })
    expect(await api.getCommands('central-01')).toEqual(before)
    expect(
      await api.createCommand('central-01', { ...attempt.body, password: 'exemplo' }),
    ).toMatchObject({ requested_by: 'ana', status: 'PENDING' })
  })
  it('429 no desarme informa a espera e não cria pedido', async () => {
    const api = await fixtureApi('?disarm=blocked')
    await api.login('ana', 'exemplo')
    const attempt = commandAttempt('central-01', 'DISARM', true)
    await expect(
      api.createCommand('central-01', { ...attempt.body, password: 'exemplo' }),
    ).rejects.toMatchObject({ status: 429, retryAfterS: 840 })
    expect(commandErrorMessage(new ApiError(429, '', null, 61))).toContain('2 minutos')
    expect(commandErrorMessage(new ApiError(403, ''))).toBe('Senha incorreta')
  })
})

describe('credencial efêmera no desarme', () => {
  it('exige a senha de novo após falha de rede, mantém cmd_id e deixa o pedido armazenado sem senha', async () => {
    const attempt = commandAttempt('central-01', 'DISARM', true)
    const bodies: string[] = []
    const send = vi.fn().mockImplementation(async (_id, body) => {
      bodies.push(JSON.stringify(body))
      if (bodies.length === 1) throw new ApiError(0, 'sem rede')
      return confirmed
    })
    await expect(submitCommandAttempt(attempt, send, 'primeira')).rejects.toThrow('sem rede')
    await expect(submitCommandAttempt(attempt, send)).rejects.toThrow('Informe sua senha')
    await submitCommandAttempt(attempt, send, 'segunda')
    const sent = bodies.map((body) => JSON.parse(body))
    expect(sent.map((body) => body.cmd_id)).toEqual([attempt.body.cmd_id, attempt.body.cmd_id])
    expect(sent.map((body) => body.password)).toEqual(['primeira', 'segunda'])
    expect(attempt.body).not.toHaveProperty('password')
    expect(send.mock.calls[0][1]).not.toBe(attempt.body)
    expect(send.mock.calls[1][1]).not.toBe(attempt.body)
    expect(send.mock.calls[0][1]).not.toBe(send.mock.calls[1][1])
  })
})

describe('destino e apresentação', () => {
  it.each([
    'https://outro.test',
    '//outro.test',
    '/\\outro.test',
    '/login',
    'javascript:alert(1)',
    '/\n/outro.test',
  ])('ignora next externo ou inválido %s', (next) => expect(safeNext(next)).toBe('/'))
  it('aceita apenas caminho interno e mantém query e fragmento', () =>
    expect(safeNext('/historico?fixture=alarm#eventos')).toBe('/historico?fixture=alarm#eventos'))
  it('usa mensagem genérica e arredonda a espera para cima', () => {
    expect(loginErrorMessage(new ApiError(401, 'usuário inexistente'))).toBe(
      loginErrorMessage(new ApiError(401, 'senha incorreta')),
    )
    expect(waitMessage(1)).toContain('1 minuto')
    expect(auditActionLabel('nova_acao')).toBe('nova_acao')
    expect(auditActionLabel('disarm_password_failed')).toBe('Senha incorreta no desarme')
  })
  it('oferece auditoria só no menu do admin', () => {
    expect(navigationFor('admin').map((item) => item.to)).toContain('/auditoria')
    expect(navigationFor('morador').map((item) => item.to)).not.toContain('/auditoria')
    expect(navigationFor('desconhecido').map((item) => item.to)).not.toContain('/auditoria')
  })
  it('não usa armazenamento do navegador para sessão ou senha', () => {
    const dir = fileURLToPath(new URL('../', import.meta.url))
    const files = readdirSync(dir, { recursive: true }).filter(
      (path) =>
        typeof path === 'string' &&
        /\.(ts|tsx)$/.test(path) &&
        !path.includes('.test.') &&
        !path.includes('ThemeToggle'),
    )
    files.forEach((file) =>
      expect(readFileSync(`${dir}/${file}`, 'utf8')).not.toMatch(/localStorage|sessionStorage/),
    )
  })
})
