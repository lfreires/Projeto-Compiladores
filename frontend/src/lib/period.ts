import { format, formatISO, isValid } from 'date-fns'

export type Period = 'all' | '24h' | '7d' | '30d' | 'custom'
export type RelativePeriod = '24h' | '7d' | '30d'
const HOURS: Record<RelativePeriod, number> = { '24h': 24, '7d': 168, '30d': 720 }
export const relativePeriod = (period: Period): RelativePeriod | undefined =>
  period === '24h' || period === '7d' || period === '30d' ? period : undefined

export function periodBounds(period: RelativePeriod, now = new Date()) {
  return {
    start: new Date(now.getTime() - HOURS[period] * 3_600_000).toISOString(),
    end: now.toISOString(),
  }
}
export function apiDate(value: string) {
  const date = new Date(value)
  return value && isValid(date) ? formatISO(date) : ''
}
export function localDateInput(value: string | null | undefined) {
  if (!value) return ''
  const date = new Date(value)
  return isValid(date) ? format(date, "yyyy-MM-dd'T'HH:mm") : ''
}
