import type { StatsParams, Stats } from './client'
import { ApiError } from './errors'

export async function fixtureStats(params: StatsParams): Promise<Stats> {
  const end = params.end ? Date.parse(params.end) : Date.now()
  const start = params.start ? Date.parse(params.start) : end - 7 * 86_400_000
  if (
    [params.start, params.end].some(
      (value) =>
        value && (!/(Z|[+-]\d{2}:\d{2})$/i.test(value) || !Number.isFinite(Date.parse(value))),
    )
  )
    throw new ApiError(422, 'Informe datas válidas com fuso horário.')
  if (start >= end) throw new ApiError(422, 'O início precisa ser anterior ao fim.')
  if (end - start > 366 * 86_400_000) throw new ApiError(422, 'O período máximo é de 366 dias.')
  const example =
    !params.include_test && end - start === 86_400_000
      ? (await import('../../../contracts/api/examples/stats/stats.only_test.json')).default
      : params.zone === 1
        ? (await import('../../../contracts/api/examples/stats/stats.zone.json')).default
        : (await import('../../../contracts/api/examples/stats/stats.week.json')).default
  return { ...example, device_id: params.device_id } as Stats
}
