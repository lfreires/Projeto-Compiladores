import {
  BellRing,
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
  Wifi,
  WifiOff,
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
export const originLabel = (value: string | null) =>
  value === 'debug'
    ? 'Depuração'
    : value === 'fpga'
      ? 'FPGA'
      : value === 'backend'
        ? 'Servidor'
        : (value ?? 'Não informada')
