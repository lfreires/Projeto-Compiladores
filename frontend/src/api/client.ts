import type { components, paths } from './schema'
import { ApiError } from './errors'
export { ApiError } from './errors'

export const USE_FIXTURES = import.meta.env.VITE_USE_FIXTURES === 'true'
type Device = components['schemas']['DeviceOverview']
type Event = components['schemas']['EventOut']
type Health = paths['/api/health']['get']['responses'][200]['content']['application/json']
export type Command = components['schemas']['CommandOut']
export type CommandCreate = components['schemas']['CommandCreate']
export type EventFilters = NonNullable<paths['/api/events']['get']['parameters']['query']>

async function request<T>(path: string, signal?: AbortSignal, body?: CommandCreate): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      signal,
      headers: {
        Accept: 'application/json',
        ...(body ? { 'Content-Type': 'application/json' } : {}),
      },
      ...(body ? { method: 'POST', body: JSON.stringify(body) } : {}),
    })
  } catch (error) {
    throw new ApiError(0, error instanceof Error ? error.message : 'Falha de rede.')
  }
  if (!response.ok) {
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
    throw new ApiError(
      response.status,
      detail ?? `Não foi possível consultar o servidor (HTTP ${response.status}).`,
      pending,
    )
  }
  return response.json() as Promise<T>
}

export function fixtureScenario() {
  const value = new URLSearchParams(window.location.search).get('fixture')
  return value === 'offline' || value === 'empty' ? value : 'alarm'
}
async function fixtureDevice(): Promise<Device> {
  const scenario = fixtureScenario()
  const device =
    scenario === 'offline'
      ? (await import('../../../contracts/api/examples/device.offline_stale.json')).default
      : scenario === 'empty'
        ? (await import('../../../contracts/api/examples/device.never_reported.json')).default
        : (await import('../../../contracts/api/examples/device.alarm.json')).default
  return (await import('./commandFixtures')).fixtureOverview(device)
}
export async function getDevices(signal?: AbortSignal): Promise<Device[]> {
  return USE_FIXTURES ? [await fixtureDevice()] : request('/devices', signal)
}
export async function getDevice(id: string, signal?: AbortSignal): Promise<Device> {
  if (!USE_FIXTURES) return request(`/devices/${encodeURIComponent(id)}`, signal)
  const device = await fixtureDevice()
  if (device.id !== id) throw new Error('Central não encontrada.')
  return device
}
export async function getEvents(filters: EventFilters, signal?: AbortSignal): Promise<Event[]> {
  if (USE_FIXTURES) {
    const events = (await import('../../../contracts/api/examples/events.list.json')).default
    return events
      .filter(
        (event) =>
          (!filters.device_id || event.device_id === filters.device_id) &&
          (filters.include_test !== false || !event.test),
      )
      .slice(0, filters.limit ?? 50)
  }
  const params = new URLSearchParams({
    include_test: String(filters.include_test ?? true),
    limit: String(filters.limit ?? 50),
  })
  if (filters.device_id) params.set('device_id', filters.device_id)
  return request(`/events?${params}`, signal)
}
export async function getHealth(signal?: AbortSignal): Promise<Health> {
  return USE_FIXTURES
    ? (await import('../../../contracts/api/examples/health.json')).default
    : request('/health', signal)
}

export async function createCommand(deviceId: string, body: CommandCreate): Promise<Command> {
  if (body.type === 'DISARM' && !body.confirm)
    throw new ApiError(422, 'Confirme o desarme antes de enviar.')
  if (!USE_FIXTURES)
    return request(`/devices/${encodeURIComponent(deviceId)}/commands`, undefined, body)
  if ((await fixtureDevice()).id !== deviceId) throw new ApiError(404, 'Central não encontrada.')
  return (await import('./commandFixtures')).createFixtureCommand(deviceId, body)
}

export async function getCommands(
  deviceId: string,
  limit = 5,
  signal?: AbortSignal,
): Promise<Command[]> {
  return USE_FIXTURES
    ? (await import('./commandFixtures')).fixtureCommands(deviceId, limit)
    : request(`/devices/${encodeURIComponent(deviceId)}/commands?limit=${limit}`, signal)
}

export async function getCommand(cmdId: string, signal?: AbortSignal): Promise<Command> {
  return USE_FIXTURES
    ? (await import('./commandFixtures')).fixtureCommand(cmdId)
    : request(`/commands/${encodeURIComponent(cmdId)}`, signal)
}
