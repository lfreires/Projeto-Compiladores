import type { components, paths } from './schema'
import { ApiError } from './errors'
import { expireSession, sessionGeneration } from './session'
export { ApiError } from './errors'

export const USE_FIXTURES = import.meta.env.VITE_USE_FIXTURES === 'true'
type Device = components['schemas']['DeviceOverview']
type Event = components['schemas']['EventOut']
type Health = paths['/api/health']['get']['responses'][200]['content']['application/json']
export type Command = components['schemas']['CommandOut']
export type CommandCreate = components['schemas']['CommandCreate']
export type User = components['schemas']['UserOut']
export type Audit = components['schemas']['AuditOut']
export type EventFilters = NonNullable<paths['/api/events']['get']['parameters']['query']>
export type Stats = components['schemas']['StatsOut']
export type StatsParams = paths['/api/stats']['get']['parameters']['query']

async function request<T>(
  path: string,
  signal?: AbortSignal,
  body?: CommandCreate | components['schemas']['LoginIn'],
  method = body ? 'POST' : 'GET',
): Promise<T> {
  const generation = sessionGeneration()
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      signal,
      credentials: 'same-origin',
      method,
      headers: {
        Accept: 'application/json',
        ...(body ? { 'Content-Type': 'application/json' } : {}),
      },
      ...(body ? { body: JSON.stringify(body) } : {}),
    })
  } catch (error) {
    throw new ApiError(0, error instanceof Error ? error.message : 'Falha de rede.')
  }
  if (!response.ok) {
    if (response.status === 401 && path !== '/auth/login') expireSession(generation)
    const payload: unknown = await response.json().catch(() => null)
    const detail =
      payload &&
      typeof payload === 'object' &&
      'detail' in payload &&
      typeof payload.detail === 'string'
        ? payload.detail
        : null
    const pending =
      payload &&
      typeof payload === 'object' &&
      'pending_cmd_id' in payload &&
      typeof payload.pending_cmd_id === 'string'
        ? payload.pending_cmd_id
        : null
    const retryAfter =
      payload &&
      typeof payload === 'object' &&
      'retry_after_s' in payload &&
      typeof payload.retry_after_s === 'number' &&
      Number.isFinite(payload.retry_after_s)
        ? Math.max(0, payload.retry_after_s)
        : null
    throw new ApiError(
      response.status,
      detail ?? `Não foi possível consultar o servidor (HTTP ${response.status}).`,
      pending,
      retryAfter,
    )
  }
  return response.status === 204 ? (undefined as T) : (response.json() as Promise<T>)
}

async function authenticatedFixture<T>(run: () => T | Promise<T>): Promise<T> {
  const generation = sessionGeneration()
  try {
    ;(await import('./authFixtures')).fixtureMe()
    return await run()
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) expireSession(generation)
    throw error
  }
}

export async function login(username: string, password: string): Promise<User> {
  return USE_FIXTURES
    ? (await import('./authFixtures')).fixtureLogin(username, password)
    : request('/auth/login', undefined, { username, password })
}
export async function logout(): Promise<void> {
  if (USE_FIXTURES) (await import('./authFixtures')).fixtureLogout()
  else await request('/auth/logout', undefined, undefined, 'POST')
}
export async function getMe(signal?: AbortSignal): Promise<User> {
  return USE_FIXTURES
    ? authenticatedFixture(async () => (await import('./authFixtures')).fixtureMe())
    : request('/auth/me', signal)
}
export async function getAudit(limit = 50, signal?: AbortSignal): Promise<Audit[]> {
  return USE_FIXTURES
    ? authenticatedFixture(async () => (await import('./authFixtures')).fixtureAudit(limit))
    : request(`/audit?limit=${limit}`, signal)
}

export function fixtureScenario() {
  const value = new URLSearchParams(window.location.search).get('fixture')
  return value === 'offline' || value === 'empty' || value === 'maintenance' ? value : 'alarm'
}
async function fixtureDevice(): Promise<Device> {
  const scenario = fixtureScenario()
  const device =
    scenario === 'offline'
      ? (await import('../../../contracts/api/examples/device.offline_stale.json')).default
      : scenario === 'empty'
        ? (await import('../../../contracts/api/examples/device.never_reported.json')).default
        : scenario === 'maintenance'
          ? (await import('../../../contracts/api/examples/device.maintenance.json')).default
          : (await import('../../../contracts/api/examples/device.alarm.json')).default
  const overview = (await import('./commandFixtures')).fixtureOverview(device)
  const user = (await import('./authFixtures')).fixtureMe()
  return user.role === 'admin' ? overview : { ...overview, diag: null }
}
export async function getDevices(signal?: AbortSignal): Promise<Device[]> {
  return USE_FIXTURES
    ? authenticatedFixture(async () => [await fixtureDevice()])
    : request('/devices', signal)
}
export async function getDevice(id: string, signal?: AbortSignal): Promise<Device> {
  if (!USE_FIXTURES) return request(`/devices/${encodeURIComponent(id)}`, signal)
  return authenticatedFixture(async () => {
    const device = await fixtureDevice()
    if (device.id !== id) throw new Error('Central não encontrada.')
    return device
  })
}
export async function getEvents(filters: EventFilters, signal?: AbortSignal): Promise<Event[]> {
  if (USE_FIXTURES) {
    return authenticatedFixture(async () => {
      const original = (await import('../../../contracts/api/examples/events.list.json')).default
      const events: Event[] =
        fixtureScenario() === 'maintenance'
          ? [
              ...original,
              ...(await import('../../../contracts/api/examples/events.faults.json')).default,
            ]
          : original
      return events
        .filter(
          (event) =>
            (!filters.device_id || event.device_id === filters.device_id) &&
            (filters.zone == null || event.zone === filters.zone) &&
            (!filters.type || event.type === filters.type) &&
            (!filters.start || Date.parse(event.received_at) >= Date.parse(filters.start)) &&
            (!filters.end || Date.parse(event.received_at) < Date.parse(filters.end)) &&
            (filters.include_test !== false || !event.test),
        )
        .sort((a, b) => Date.parse(b.received_at) - Date.parse(a.received_at) || b.id - a.id)
        .slice(0, filters.limit ?? 50)
    })
  }
  const params = new URLSearchParams({
    include_test: String(filters.include_test ?? true),
    limit: String(filters.limit ?? 50),
  })
  if (filters.device_id) params.set('device_id', filters.device_id)
  if (filters.zone != null) params.set('zone', String(filters.zone))
  if (filters.type) params.set('type', filters.type)
  if (filters.start) params.set('start', filters.start)
  if (filters.end) params.set('end', filters.end)
  return request(`/events?${params}`, signal)
}
export async function getStats(params: StatsParams, signal?: AbortSignal): Promise<Stats> {
  if (USE_FIXTURES)
    return authenticatedFixture(async () => {
      if ((await fixtureDevice()).id !== params.device_id)
        throw new ApiError(404, 'Central não encontrada.')
      return (await import('./statsFixtures')).fixtureStats(params)
    })
  const query = new URLSearchParams({
    device_id: params.device_id,
    include_test: String(params.include_test ?? false),
  })
  if (params.zone != null) query.set('zone', String(params.zone))
  if (params.start) query.set('start', params.start)
  if (params.end) query.set('end', params.end)
  return request(`/stats?${query}`, signal)
}
export async function getHealth(signal?: AbortSignal): Promise<Health> {
  return USE_FIXTURES
    ? (await import('../../../contracts/api/examples/health.json')).default
    : request('/health', signal)
}

export async function createCommand(deviceId: string, body: CommandCreate): Promise<Command> {
  if (body.type === 'DISARM' && !body.confirm)
    throw new ApiError(422, 'Confirme o desarme antes de enviar.')
  if (body.type === 'DISARM' && !body.password)
    throw new ApiError(422, 'Informe sua senha para desarmar.')
  if (!USE_FIXTURES)
    return request(`/devices/${encodeURIComponent(deviceId)}/commands`, undefined, body)
  return authenticatedFixture(async () => {
    if (body.type === 'DISARM')
      (await import('./authFixtures')).fixtureDisarmPassword(body.password!)
    if ((await fixtureDevice()).id !== deviceId) throw new ApiError(404, 'Central não encontrada.')
    return (await import('./commandFixtures')).createFixtureCommand(deviceId, body)
  })
}

export async function getCommands(
  deviceId: string,
  limit = 5,
  signal?: AbortSignal,
): Promise<Command[]> {
  return USE_FIXTURES
    ? authenticatedFixture(async () =>
        (await import('./commandFixtures')).fixtureCommands(deviceId, limit),
      )
    : request(`/devices/${encodeURIComponent(deviceId)}/commands?limit=${limit}`, signal)
}

export async function getCommand(cmdId: string, signal?: AbortSignal): Promise<Command> {
  return USE_FIXTURES
    ? authenticatedFixture(async () => (await import('./commandFixtures')).fixtureCommand(cmdId))
    : request(`/commands/${encodeURIComponent(cmdId)}`, signal)
}
