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
  const mutation = useCreateCommand()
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

  function send(request: CommandAttempt) {
    if (sending.current || blocked) return
    sending.current = true
    setAttempt(request)
    mutation.mutate(request, {
      onSuccess: (command) => setFollowId(command.cmd_id),
      onError: (error) => {
        if (error instanceof ApiError && error.pendingCmdId) setFollowId(error.pendingCmdId)
      },
      onSettled: () => {
        sending.current = false
      },
    })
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
    start: (confirmed = false) => {
      if (sending.current || blocked || retryAvailable || !availability.type) return
      send(commandAttempt(device.id, availability.type, confirmed))
    },
    retry: () => {
      if (attempt) send(attempt)
    },
  }
}
