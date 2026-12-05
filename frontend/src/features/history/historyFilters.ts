import type { EventFilters } from '../../api/client'
import type { RangeSelection } from '../../components/PeriodFields'
import { eventTypes } from '../../lib/domain'

export function readHistoryFilters(params: URLSearchParams): EventFilters {
  const zone = Number(params.get('zone'))
  const type = params.get('type')
  return {
    zone: [1, 2, 3, 4].includes(zone) ? zone : undefined,
    type: type && Object.hasOwn(eventTypes, type) ? (type as EventFilters['type']) : undefined,
    start: params.get('start') || undefined,
    end: params.get('end') || undefined,
    include_test: params.get('include_test') !== 'false',
    limit: 50,
  }
}
export function historyRange(params: URLSearchParams): RangeSelection {
  const raw = params.get('period')
  const filters = readHistoryFilters(params)
  const period =
    raw === '24h' || raw === '7d' || raw === '30d' || raw === 'custom'
      ? raw
      : filters.start || filters.end
        ? 'custom'
        : 'all'
  return { period, start: filters.start ?? undefined, end: filters.end ?? undefined }
}
export function updateHistoryFilters(
  previous: URLSearchParams,
  values: Record<string, string | number | boolean | null | undefined>,
) {
  const next = new URLSearchParams(previous)
  Object.entries(values).forEach(([key, value]) => {
    if (value == null || value === '') next.delete(key)
    else next.set(key, String(value))
  })
  return next
}
