import { useEffect, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { ApiError, type Command } from '../../api/client'
import { commandAttempt, type CommandAttempt } from '../../api/commandAttempt'
import { queryKeys, useCommand, useCreateCommand } from '../../api/queries'
import type { components } from '../../api/schema'
import { commandAvailability } from '../../lib/commands'

export function useCommandControl(
  device: components['schemas']['DeviceOverview'],
  pending: Command | undefined,
  commandsReady: boolean,
) {
  const [attempt, setAttempt] = useState<CommandAttempt | null>(null)
  const [followId, setFollowId] = useState<string | null>(null)
  const sending = useRef(false)
  const password = useRef<string | undefined>(undefined)
  const mutation = useCreateCommand(() => {
    const value = password.current
    password.current = undefined
    return value
  })
  const client = useQueryClient()
  const tracked = useCommand(pending?.cmd_id ?? followId)
  const current = tracked.data ?? pending
  const availability = commandAvailability(device)
  const conflict =
    mutation.error instanceof ApiError &&
    mutation.error.status === 409 &&
    Boolean(mutation.error.pendingCmdId)
  const retryAvailable =
    mutation.isError &&
    !conflict &&
    (!(mutation.error instanceof ApiError) ||
      mutation.error.status === 0 ||
      mutation.error.status >= 500)
  const busy =
    mutation.isPending ||
    Boolean(pending) ||
    Boolean((pending?.cmd_id ?? followId) && !current) ||
    current?.terminal === false
  const blocked = Boolean(availability.reason) || !commandsReady || busy

  useEffect(() => {
    if (!current?.terminal) return
    // A rebusca também recupera o overview se o SSE de confirmação se perdeu.
    void client.invalidateQueries({ queryKey: queryKeys.commands(device.id) })
    void client.invalidateQueries({ queryKey: queryKeys.device(device.id) })
    void client.invalidateQueries({ queryKey: queryKeys.devices })
  }, [client, device.id, current?.terminal, current?.cmd_id])

  async function send(request: CommandAttempt, secret?: string): Promise<boolean> {
    if (sending.current || blocked) return false
    sending.current = true
    setAttempt(request)
    password.current = secret
    try {
      const command = await mutation.mutateAsync(request)
      setFollowId(command.cmd_id)
      return true
    } catch (error) {
      if (error instanceof ApiError && error.pendingCmdId) {
        setFollowId(error.pendingCmdId)
        return true
      }
      return false
    } finally {
      password.current = undefined
      sending.current = false
    }
  }

  return {
    current,
    tracked,
    mutation,
    conflict,
    retryAvailable,
    busy,
    blocked,
    availability,
    start: (confirmed = false, secret?: string) => {
      if (sending.current || blocked || retryAvailable || !availability.type)
        return Promise.resolve(false)
      return send(commandAttempt(device.id, availability.type, confirmed), secret)
    },
    retry: (secret?: string) => (attempt ? send(attempt, secret) : Promise.resolve(false)),
    retryType: retryAvailable ? attempt?.body.type : undefined,
  }
}
