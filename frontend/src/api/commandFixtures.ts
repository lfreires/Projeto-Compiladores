import forwarded from '../../../contracts/api/examples/commands/command.forwarded.json'
import confirmed from '../../../contracts/api/examples/commands/command.confirmed.json'
import refused from '../../../contracts/api/examples/commands/command.refused.json'
import noResponse from '../../../contracts/api/examples/commands/command.no_response.json'
import history from '../../../contracts/api/examples/commands/commands.list.json'
import type { components } from './schema'
import { ApiError } from './errors'
import { fixtureMe } from './authFixtures'

type Command = components['schemas']['CommandOut']
type Device = components['schemas']['DeviceOverview']
type Notice = { device_id: string; cmd_id: string }
const commands = new Map<string, Command[]>()
const reports = new Map<string, { state: 'ARMADA' | 'DESARMADA'; at: string }>()
const listeners = new Set<(notice: Notice) => void>()

function list(deviceId: string): Command[] {
  if (!commands.has(deviceId))
    commands.set(deviceId, history.map((item) => ({ ...item, device_id: deviceId })) as Command[])
  return commands.get(deviceId)!
}

function announce(command: Command) {
  listeners.forEach((receive) => receive({ device_id: command.device_id, cmd_id: command.cmd_id }))
}

export function subscribeFixtureCommands(receive: (notice: Notice) => void) {
  listeners.add(receive)
  return () => {
    listeners.delete(receive)
  }
}

export function fixtureCommands(deviceId: string, limit: number): Command[] {
  return structuredClone(list(deviceId).slice(0, limit))
}

export function fixtureCommand(cmdId: string): Command {
  const item = [...commands.values()].flat().find((item) => item.cmd_id === cmdId)
  if (!item) throw new ApiError(404, 'Comando não encontrado.')
  return structuredClone(item)
}

export function fixtureOverview(device: Device): Device {
  const report = reports.get(device.id)
  if (!report) return device
  // Um retrato simulado só fica disponível depois da confirmação da central fictícia.
  return {
    ...device,
    central_state: report.state,
    last_seen_at: report.at,
    degraded: false,
    open_incident: null,
    zones: device.zones.map((zone) => ({
      ...zone,
      state: report.state === 'ARMADA' ? 'VIGIA' : 'MONITORA',
      al: false,
      deg: false,
      fault: false,
      sensor_a: null,
      sensor_b: null,
    })),
  }
}

export function createFixtureCommand(
  deviceId: string,
  body: components['schemas']['CommandCreate'],
): Command {
  const items = list(deviceId)
  const existing = items.find((item) => item.cmd_id === body.cmd_id)
  if (existing) {
    if (existing.type !== body.type)
      throw new ApiError(409, 'Identificador já usado para outro pedido.')
    return structuredClone(existing)
  }
  const pending = items.find((item) => !item.terminal)
  if (pending) throw new ApiError(409, 'Já existe um comando em andamento.', pending.cmd_id)
  const now = Date.now()
  const item: Command = {
    ...(forwarded as Command),
    cmd_id: body.cmd_id,
    device_id: deviceId,
    type: body.type,
    requested_by: fixtureMe().username,
    status: 'PENDING',
    forwarded_at: null,
    issued_at: new Date(now).toISOString(),
    expires_at: new Date(now + 15_000).toISOString(),
  }
  items.unshift(item)
  const mode = new URLSearchParams(window.location.search).get('command')
  const type = body.type
  setTimeout(() => {
    Object.assign(item, { status: 'FORWARDED', forwarded_at: new Date().toISOString() })
    announce(item)
  }, 300)
  setTimeout(
    () => {
      const result = (
        mode === 'refuse' ? refused : mode === 'silent' ? noResponse : confirmed
      ) as Command
      Object.assign(item, {
        status: result.status,
        terminal: result.terminal,
        reason: result.reason,
        central_state:
          result.status === 'CONFIRMED'
            ? type === 'ARM'
              ? 'ARMADA'
              : 'DESARMADA'
            : result.central_state,
        completed_at: new Date().toISOString(),
      })
      if (item.status === 'CONFIRMED')
        reports.set(deviceId, {
          state: type === 'ARM' ? 'ARMADA' : 'DESARMADA',
          at: item.completed_at!,
        })
      announce(item)
    },
    mode === 'silent' ? 3_000 : 1_200,
  )
  return structuredClone(item)
}
