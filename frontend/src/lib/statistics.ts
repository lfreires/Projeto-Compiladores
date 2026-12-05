import type { Stats } from '../api/client'

export function duration(seconds: number) {
  if (!Number.isFinite(seconds) || seconds < 0) return '—'
  const total = Math.floor(seconds)
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const rest = total % 60
  if (hours) return `${hours} h ${String(minutes).padStart(2, '0')} min`
  return minutes ? `${minutes} min${rest ? ` ${rest} s` : ''}` : `${rest} s`
}
export const degradedPercent = (ratio: number | null) =>
  ratio == null
    ? '—'
    : new Intl.NumberFormat('pt-BR', { style: 'percent', maximumFractionDigits: 2 }).format(ratio)
export const hasHiddenTests = (stats: Pick<Stats, 'triggers' | 'hidden_test_triggers'>) =>
  stats.triggers === 0 && stats.hidden_test_triggers > 0
export function bucketLabel(
  value: string,
  bucket: Stats['bucket'],
  timezone: string,
  full = false,
) {
  try {
    return new Intl.DateTimeFormat('pt-BR', {
      timeZone: timezone,
      ...(bucket === 'day' || full ? ({ day: '2-digit', month: '2-digit' } as const) : {}),
      ...(bucket === 'hour' ? ({ hour: '2-digit', minute: '2-digit' } as const) : {}),
    }).format(new Date(value))
  } catch {
    return value
  }
}
