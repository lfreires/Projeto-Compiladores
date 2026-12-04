import type { components } from './schema'

export type CommandAttempt = {
  deviceId: string
  body: Omit<components['schemas']['CommandCreate'], 'password'>
}

export function commandAttempt(
  deviceId: string,
  type: components['schemas']['CommandType'],
  confirmed = false,
): CommandAttempt {
  if (type === 'DISARM' && !confirmed) throw new Error('Confirme o desarme antes de enviar.')
  return { deviceId, body: { cmd_id: crypto.randomUUID(), type, confirm: confirmed } }
}

export async function submitCommandAttempt(
  attempt: CommandAttempt,
  send: (
    deviceId: string,
    body: components['schemas']['CommandCreate'],
  ) => Promise<components['schemas']['CommandOut']>,
  password?: string,
) {
  if (attempt.body.type === 'DISARM' && !attempt.body.confirm)
    throw new Error('Confirme o desarme antes de enviar.')
  if (attempt.body.type === 'DISARM' && !password)
    throw new Error('Informe sua senha para desarmar.')
  const body = { ...attempt.body, ...(attempt.body.type === 'DISARM' ? { password } : {}) }
  try {
    return await send(attempt.deviceId, body)
  } finally {
    delete body.password
  }
}
