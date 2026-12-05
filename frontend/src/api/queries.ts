import { queryOptions, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  createCommand,
  getCommand,
  getCommands,
  getDevice,
  getDevices,
  getEvents,
  getHealth,
  getStats,
  getMe,
  getAudit,
  login,
  logout,
  type Command,
  type EventFilters,
  type StatsParams,
} from './client'
import { submitCommandAttempt, type CommandAttempt } from './commandAttempt'
import { expireSession, resumeSession, sessionGeneration, sessionRevoked } from './session'
import { queryDefaults } from './queryDefaults'
import { periodBounds, type RelativePeriod } from '../lib/period'

export const OVERVIEW_INTERVAL = 15_000
export const COMMAND_INTERVAL = 2_000
export const queryKeys = {
  me: ['me'] as const,
  audit: (limit: number) => ['audit', limit] as const,
  devices: ['devices'] as const,
  device: (id: string) => ['device', id] as const,
  events: (filters: EventFilters, period?: RelativePeriod) =>
    ['events', filters.device_id ?? null, filters, period ?? null] as const,
  stats: (params: StatsParams, period?: RelativePeriod) =>
    ['stats', params.device_id, params, period ?? null] as const,
  health: ['health'] as const,
  commands: (id: string) => ['commands', id] as const,
  command: (id: string) => ['command', id] as const,
}
export const meOptions = () =>
  queryOptions({
    queryKey: queryKeys.me,
    queryFn: ({ signal }) => getMe(signal),
    retry: false,
    staleTime: 5_000,
  })
export const useMe = () => useQuery(meOptions())
export const auditOptions = (limit = 50) =>
  queryOptions({
    queryKey: queryKeys.audit(limit),
    queryFn: ({ signal }) => getAudit(limit, signal),
    retry: queryDefaults.retry,
  })
export const useAudit = (limit = 50) => useQuery(auditOptions(limit))
export function useLogin() {
  const client = useQueryClient()
  // Credenciais não passam pelo cache de mutações.
  return async (username: string, password: string) => {
    const user = await login(username, password)
    await client.cancelQueries()
    client.clear()
    client.setQueryData(queryKeys.me, user)
    resumeSession()
    return user
  }
}
export const logoutOptions = () => ({
  mutationFn: logout,
  retry: false as const,
  onSuccess: () => expireSession(),
})
export const useLogout = () => useMutation(logoutOptions())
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
export const useEvents = (filters: EventFilters, period?: RelativePeriod, enabled = true) =>
  useQuery({
    queryKey: queryKeys.events(filters, period),
    queryFn: ({ signal }) =>
      getEvents({ ...filters, ...(period ? periodBounds(period) : {}) }, signal),
    enabled: Boolean(filters.device_id) && enabled,
  })
export const statsOptions = (params: StatsParams, period?: RelativePeriod, enabled = true) =>
  queryOptions({
    queryKey: queryKeys.stats(params, period),
    // Atalhos são janelas móveis: uma rebusca por SSE precisa incluir o disparo que acabou de chegar.
    queryFn: ({ signal }) =>
      getStats({ ...params, ...(period ? periodBounds(period) : {}) }, signal),
    enabled: Boolean(params.device_id) && enabled,
  })
export const useStats = (params: StatsParams, period?: RelativePeriod, enabled = true) =>
  useQuery(statsOptions(params, period, enabled))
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

export function useCreateCommand(takePassword: () => string | undefined) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (attempt: CommandAttempt) =>
      submitCommandAttempt(attempt, createCommand, takePassword()),
    retry: false,
    onMutate: () => sessionGeneration(),
    onSuccess: (command, _attempt, generation) => {
      if (sessionRevoked() || generation !== sessionGeneration()) return
      client.setQueryData<Command>(queryKeys.command(command.cmd_id), (old) =>
        old?.terminal ? old : command,
      )
      void client.invalidateQueries({ queryKey: queryKeys.command(command.cmd_id) })
      void client.invalidateQueries({ queryKey: queryKeys.commands(command.device_id) })
    },
  })
}
