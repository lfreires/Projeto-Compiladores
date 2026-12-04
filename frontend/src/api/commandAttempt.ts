import type { components } from './schema'

export type CommandAttempt = {
  deviceId: string
  body: components['schemas']['CommandCreate']
}

export function commandAttempt(
  deviceId: string,
  type: components['schemas']['CommandType'],
  confirmed = false,
): CommandAttempt {
  if (type === 'DISARM' && !confirmed) throw new Error('Confirme o desarme antes de enviar.')
  return { deviceId, body: { cmd_id: crypto.randomUUID(), type, confirm: confirmed } }
}

export function submitCommandAttempt(
  attempt: CommandAttempt,
  send: (
    deviceId: string,
    body: components['schemas']['CommandCreate'],
  ) => Promise<components['schemas']['CommandOut']>,
) {
  if (attempt.body.type === 'DISARM' && !attempt.body.confirm)
    throw new Error('Confirme o desarme antes de enviar.')
  return send(attempt.deviceId, attempt.body)
}
