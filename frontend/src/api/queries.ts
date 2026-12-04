import { useQuery } from '@tanstack/react-query'
import { getDevice, getDevices, getEvents, getHealth, type EventFilters } from './client'

export const OVERVIEW_INTERVAL = 15_000
export const queryKeys = {
  devices: ['devices'] as const,
  device: (id: string) => ['device', id] as const,
  events: (filters: EventFilters) => ['events', filters.device_id ?? null, filters] as const,
  health: ['health'] as const,
}
export const useDevices = () =>
  useQuery({
    queryKey: queryKeys.devices,
    queryFn: ({ signal }) => getDevices(signal),
    refetchInterval: OVERVIEW_INTERVAL,
  })
export const useDevice = (id: string) =>
  useQuery({
    queryKey: queryKeys.device(id),
    queryFn: ({ signal }) => getDevice(id, signal),
    enabled: Boolean(id),
    refetchInterval: OVERVIEW_INTERVAL,
  })
export const useEvents = (filters: EventFilters) =>
  useQuery({
    queryKey: queryKeys.events(filters),
    queryFn: ({ signal }) => getEvents(filters, signal),
    enabled: Boolean(filters.device_id),
  })
export const useHealth = () =>
  useQuery({
    queryKey: queryKeys.health,
    queryFn: ({ signal }) => getHealth(signal),
    refetchInterval: OVERVIEW_INTERVAL,
  })
