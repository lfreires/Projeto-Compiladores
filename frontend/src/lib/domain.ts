import {
  BellRing,
  CheckCircle2,
  Clock3,
  CircleHelp,
  Eye,
  Lock,
  ShieldAlert,
  ShieldCheck,
  ShieldOff,
  Siren,
  Timer,
  TriangleAlert,
  Unlock,
  XCircle,
  Wifi,
  WifiOff,
  Wrench,
  type LucideIcon,
} from 'lucide-react'
import type { components } from '../api/schema'

export type Tone = 'ok' | 'alarm' | 'warning' | 'neutral' | 'muted'
export type Presentation = { label: string; tone: Tone; icon: LucideIcon; pulse?: boolean }

export const zoneStates = {
  VIGIA: { label: 'Vigiando', tone: 'ok', icon: ShieldCheck },
  MONITORA: { label: 'Monitorando', tone: 'neutral', icon: Eye },
  ISOLADA: { label: 'Isolada — cobertura reduzida', tone: 'muted', icon: ShieldOff },
  CONFIRMA: {
    label: 'Alarme — aguardando confirmação',
    tone: 'alarm',
    icon: ShieldAlert,
    pulse: true,
  },
  AL_NORMAL: { label: 'Alarme confirmado', tone: 'alarm', icon: Siren },
  AL_DEG: { label: 'Alarme degradado', tone: 'alarm', icon: TriangleAlert },
} satisfies Record<string, Presentation>

export const centralStates = {
  DESARMADA: { label: 'Desarmada', tone: 'neutral', icon: Unlock },
  ARMADA: { label: 'Armada', tone: 'ok', icon: Lock },
  ATRASO: { label: 'Atraso em contagem', tone: 'warning', icon: Timer },
  DISPARO: { label: 'Disparo', tone: 'alarm', icon: BellRing },
} satisfies Record<string, Presentation>

export const eventTypes = {
  zone_state_changed: { label: 'Estado da zona alterado', tone: 'neutral', icon: ShieldAlert },
  central_state_changed: { label: 'Estado da central alterado', tone: 'neutral', icon: Lock },
  fault: { label: 'Falha reportada', tone: 'warning', icon: TriangleAlert },
  device_online: { label: 'Central conectada', tone: 'ok', icon: Wifi },
  device_offline: { label: 'Central desconectada', tone: 'muted', icon: WifiOff },
} satisfies Record<string, Presentation>

export const commandStates = {
  PENDING: { label: 'Enviando…', tone: 'neutral', icon: Timer },
  FORWARDED: { label: 'Aguardando a central…', tone: 'warning', icon: Timer },
  CONFIRMED: { label: 'Confirmado', tone: 'ok', icon: CheckCircle2 },
  REFUSED: { label: 'Recusado', tone: 'warning', icon: XCircle },
  EXPIRED: { label: 'Expirado antes de chegar', tone: 'warning', icon: Clock3 },
  INVALID: { label: 'Recusado pelo gateway', tone: 'warning', icon: TriangleAlert },
  NO_RESPONSE: { label: 'Sem confirmação', tone: 'warning', icon: CircleHelp },
} satisfies Record<components['schemas']['CommandStatus'], Presentation>

const commandReasons: Record<string, string> = {
  debug_refused: 'A central simulada recusou o pedido.',
  central_silent: 'A central não respondeu em 3 segundos.',
  gateway_silent: 'O gateway não respondeu no prazo de 15 segundos.',
  expired: 'O pedido chegou depois do prazo de validade.',
  clock_not_synced: 'O relógio do gateway ainda não está sincronizado.',
  bad_payload: 'O gateway recebeu um pedido inválido.',
  duplicate: 'Este pedido já foi recebido; nada foi executado novamente.',
}

export const commandPresentation = (value: string | null) => lookup(commandStates, value)
export const commandReason = (value: string | null) =>
  value ? (Object.hasOwn(commandReasons, value) ? commandReasons[value] : value) : null
export const commandTypeLabel = (value: components['schemas']['CommandType']) =>
  value === 'ARM' ? 'Armar' : 'Desarmar'

export const roleLabel = (role: string | undefined) =>
  role === 'admin' ? 'Admin' : role === 'morador' ? 'Morador' : (role ?? 'Não informado')
const auditActions: Record<string, string> = {
  login: 'Entrada no painel',
  login_failed: 'Falha no login',
  login_blocked: 'Login bloqueado',
  logout: 'Saída do painel',
  command: 'Comando solicitado',
  disarm_password_failed: 'Senha incorreta no desarme',
}
export const auditActionLabel = (action: string) =>
  Object.hasOwn(auditActions, action) ? auditActions[action] : action

function lookup(table: Record<string, Presentation>, value: string | null): Presentation {
  if (!value) return { label: 'Sem dados', tone: 'muted', icon: CircleHelp }
  return Object.hasOwn(table, value)
    ? table[value]
    : { label: `Desconhecido (${value})`, tone: 'muted', icon: CircleHelp }
}
export const zonePresentation = (value: components['schemas']['ZoneOut']['state'] | null) =>
  lookup(zoneStates, value)
export const centralPresentation = (
  value: components['schemas']['DeviceOverview']['central_state'],
) => lookup(centralStates, value)
export const eventPresentation = (value: components['schemas']['EventOut']['type']) =>
  lookup(eventTypes, value)

export const maintenance = {
  fault: { label: 'Em falha', tone: 'warning', icon: Wrench },
  degraded: { label: 'Degradada', tone: 'warning', icon: TriangleAlert },
  alarm: { label: 'Alarme ativo', tone: 'alarm', icon: BellRing },
} satisfies Record<string, Presentation>
export const degradedModeText = 'Modo degradado: há zona isolada, em falha ou degradada'
export function zoneMaintenance(zone: components['schemas']['ZoneOut']): Presentation[] {
  const badges: Presentation[] = []
  if (zone.fault) badges.push(maintenance.fault)
  if (zone.deg || zone.state === 'AL_DEG') badges.push(maintenance.degraded)
  if (zone.al && !['CONFIRMA', 'AL_NORMAL', 'AL_DEG'].includes(zone.state))
    badges.push(maintenance.alarm)
  return badges
}
export function faultPresentation(
  event: Pick<components['schemas']['EventOut'], 'type' | 'fault_active'>,
): Presentation {
  if (event.type !== 'fault') return eventPresentation(event.type)
  return {
    label:
      event.fault_active === true
        ? 'Falha ativada'
        : event.fault_active === false
          ? 'Falha encerrada'
          : 'Falha',
    tone: event.fault_active === false ? 'ok' : 'warning',
    icon: event.fault_active === false ? CheckCircle2 : Wrench,
  }
}
export const faultCodeLabel = (code: string | null) =>
  code === 'zone_fault' ? 'Falha de zona' : code
const resetReasons: Record<string, string> = {
  POWERON: 'Ligação da alimentação',
  TASK_WDT: 'Watchdog de tarefa',
  SOFTWARE: 'Reinicialização por software',
  PANIC: 'Falha crítica',
  INT_WDT: 'Watchdog de interrupção',
  WDT: 'Watchdog',
  BROWNOUT: 'Queda de tensão',
  EXTERNAL: 'Reset externo',
  DEEPSLEEP: 'Retorno do sono profundo',
  SDIO: 'Reset por SDIO',
  UNKNOWN: 'Desconhecido',
}
export const resetReasonLabel = (value: string | null) =>
  value == null ? 'Não informado' : Object.hasOwn(resetReasons, value) ? resetReasons[value] : value
export const originLabel = (value: string | null) =>
  value === 'debug'
    ? 'Depuração'
    : value === 'fpga'
      ? 'FPGA'
      : value === 'backend'
        ? 'Servidor'
        : (value ?? 'Não informada')
