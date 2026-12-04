import { queryOptions, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  createCommand,
  getCommand,
  getCommands,
  getDevice,
  getDevices,
  getEvents,
  getHealth,
  type Command,
  type EventFilters,
} from './client'
import { submitCommandAttempt, type CommandAttempt } from './commandAttempt'

export const OVERVIEW_INTERVAL = 15_000
export const COMMAND_INTERVAL = 2_000
export const queryKeys = {
  devices: ['devices'] as const,
  device: (id: string) => ['device', id] as const,
  events: (filters: EventFilters) => ['events', filters.device_id ?? null, filters] as const,
  health: ['health'] as const,
  commands: (id: string) => ['commands', id] as const,
  command: (id: string) => ['command', id] as const,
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

export const useCommands = (deviceId: string, limit = 5) =>
  useQuery({
    queryKey: [...queryKeys.commands(deviceId), limit],
    queryFn: ({ signal }) => getCommands(deviceId, limit, signal),
    enabled: Boolean(deviceId),
    refetchInterval: (query) =>
      query.state.data?.some((item) => !item.terminal) ? COMMAND_INTERVAL : OVERVIEW_INTERVAL,
  })

export const commandOptions = (cmdId: string | null) =>
  queryOptions({
    queryKey: queryKeys.command(cmdId ?? ''),
    queryFn: ({ signal }) => getCommand(cmdId!, signal),
    enabled: Boolean(cmdId),
    refetchInterval: (query) => (query.state.data?.terminal ? false : COMMAND_INTERVAL),
    staleTime: 0,
  })

export const useCommand = (cmdId: string | null) => useQuery(commandOptions(cmdId))

export function useCreateCommand() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (attempt: CommandAttempt) => submitCommandAttempt(attempt, createCommand),
    retry: false,
    onSuccess: (command) => {
      client.setQueryData<Command>(queryKeys.command(command.cmd_id), (old) =>
        old?.terminal ? old : command,
      )
      void client.invalidateQueries({ queryKey: queryKeys.command(command.cmd_id) })
      void client.invalidateQueries({ queryKey: queryKeys.commands(command.device_id) })
    },
  })
}
