import type { components, paths } from './schema'

export const USE_FIXTURES = import.meta.env.VITE_USE_FIXTURES === 'true'
type Device = components['schemas']['DeviceOverview']
type Event = components['schemas']['EventOut']
type Health = paths['/api/health']['get']['responses'][200]['content']['application/json']
export type EventFilters = NonNullable<paths['/api/events']['get']['parameters']['query']>

async function request<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`/api${path}`, { signal, headers: { Accept: 'application/json' } })
  if (!response.ok)
    throw new Error(`Não foi possível consultar o servidor (HTTP ${response.status}).`)
  return response.json() as Promise<T>
}

export function fixtureScenario() {
  const value = new URLSearchParams(window.location.search).get('fixture')
  return value === 'offline' || value === 'empty' ? value : 'alarm'
}
async function fixtureDevice(): Promise<Device> {
  const scenario = fixtureScenario()
  if (scenario === 'offline')
    return (await import('../../../contracts/api/examples/device.offline_stale.json')).default
  if (scenario === 'empty')
    return (await import('../../../contracts/api/examples/device.never_reported.json')).default
  return (await import('../../../contracts/api/examples/device.alarm.json')).default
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
