import { renderToStaticMarkup } from 'react-dom/server'
import { Children, isValidElement } from 'react'
import { describe, expect, it, vi } from 'vitest'
import week from '../../../../contracts/api/examples/stats/stats.week.json'
import onlyTest from '../../../../contracts/api/examples/stats/stats.only_test.json'
import type { Stats } from '../../api/client'
import { duration, degradedPercent, bucketLabel } from '../../lib/statistics'
import { periodBounds, apiDate, localDateInput } from '../../lib/period'
import { readHistoryFilters, historyRange, updateHistoryFilters } from '../history/historyFilters'
import { HiddenTestsNotice } from './HiddenTestsNotice'
import { StatsSummary } from './StatsSummary'
import { TriggerChart } from './TriggerChart'
import { ZoneStatsTable } from './ZoneStatsTable'
import { navigationFor } from '../../app/navigation'

describe('apresentação de estatísticas', () => {
  it.each([
    [0, '0 s'],
    [45, '45 s'],
    [199, '3 min 19 s'],
    [3600, '1 h 00 min'],
    [7500, '2 h 05 min'],
    [5400, '1 h 30 min'],
  ])('formata %s segundos como %s', (seconds, text) => expect(duration(Number(seconds))).toBe(text))
  it('mantém proporção nula distinta de zero', () => {
    expect(degradedPercent(null)).toBe('—')
    expect(degradedPercent(0)).toBe('0%')
    expect(degradedPercent(0.3333)).toBe('33,33%')
    const html = renderToStaticMarkup(<StatsSummary stats={onlyTest as Stats} />)
    expect(html).toContain('—')
    expect(html).toContain('3 min 19 s')
  })
  it('avisa sobre testes ocultos somente quando não há disparos e oferece incluir', () => {
    const html = renderToStaticMarkup(
      <HiddenTestsNotice stats={onlyTest as Stats} onInclude={() => {}} />,
    )
    expect(html).toContain('Há 4 disparos de teste ocultos')
    expect(html).toContain('Incluir testes')
    expect(
      renderToStaticMarkup(<HiddenTestsNotice stats={week as Stats} onInclude={() => {}} />),
    ).toBe('')
  })
  it('o botão do aviso aciona a inclusão de testes', () => {
    const onInclude = vi.fn()
    const notice = HiddenTestsNotice({ stats: onlyTest as Stats, onInclude })
    const button = Children.toArray(notice?.props.children).find(
      (child) => isValidElement<{ onClick?: () => void }>(child) && child.props.onClick,
    )
    expect(isValidElement<{ onClick: () => void }>(button)).toBe(true)
    if (isValidElement<{ onClick: () => void }>(button)) button.props.onClick()
    expect(onInclude).toHaveBeenCalledOnce()
  })
  it('rotula hora e dia no fuso da resposta, independentemente do fuso do navegador', () => {
    expect(bucketLabel('2026-12-05T02:00:00Z', 'day', 'America/Sao_Paulo')).toBe('04/12')
    expect(bucketLabel('2026-12-05T15:00:00Z', 'hour', 'America/Sao_Paulo')).toBe('12:00')
    expect(bucketLabel('2026-12-05T15:00:00Z', 'hour', 'UTC')).toBe('15:00')
  })
  it.each([week, onlyTest])(
    'exibe série $bucket e alternativa em tabela, inclusive zerada',
    (stats) => {
      const html = renderToStaticMarkup(<TriggerChart stats={stats as Stats} />)
      expect(html).toContain(stats.bucket === 'hour' ? 'Disparos por hora' : 'Disparos por dia')
      expect(html).toContain('Ver dados do gráfico')
      expect(html.match(/<time /g)).toHaveLength(stats.series.length)
    },
  )
  it('destaca top_zones na ordem informada pelo backend e usa fault_s', () => {
    const html = renderToStaticMarkup(<ZoneStatsTable stats={week as Stats} />)
    expect(html).toContain('Posição 1 em disparos')
    expect(html).toContain('1 h 30 min')
  })
  it.each(['admin', 'morador'])('mostra Estatísticas ao papel %s', (role) =>
    expect(navigationFor(role).map((item) => item.to)).toContain('/estatisticas'),
  )
})
describe('períodos e filtros compartilháveis', () => {
  it('atalhos têm 24 h, 7 dias e 30 dias e datas ISO com fuso', () => {
    for (const [period, hours] of [
      ['24h', 24],
      ['7d', 168],
      ['30d', 720],
    ] as const) {
      const range = periodBounds(period, new Date('2026-12-05T15:00:00Z'))
      expect(Date.parse(range.end) - Date.parse(range.start)).toBe(hours * 3_600_000)
      expect(range.start).toMatch(/(Z|[+-]\d{2}:\d{2})$/)
    }
    const input = '2026-12-05T12:34'
    expect(localDateInput(apiDate(input))).toBe(input)
  })
  it('mantém zona, tipo, datas, testes e central na URL e recupera os filtros', () => {
    const initial = new URLSearchParams('fixture=alarm&device_id=central-sim')
    const url = updateHistoryFilters(initial, {
      zone: 2,
      type: 'fault',
      include_test: false,
      period: 'custom',
      start: week.start,
      end: week.end,
    })
    expect(readHistoryFilters(new URLSearchParams(url.toString()))).toEqual({
      zone: 2,
      type: 'fault',
      include_test: false,
      start: week.start,
      end: week.end,
      limit: 50,
    })
    expect(historyRange(url)).toEqual({ period: 'custom', start: week.start, end: week.end })
    expect(url.get('device_id')).toBe('central-sim')
    expect(url.get('fixture')).toBe('alarm')
    const cleared = updateHistoryFilters(url, {
      zone: undefined,
      type: '',
      period: '7d',
      start: undefined,
      end: undefined,
    })
    expect(historyRange(cleared).period).toBe('7d')
    expect(readHistoryFilters(cleared).zone).toBeUndefined()
    expect(initial.toString()).toBe('fixture=alarm&device_id=central-sim')
  })
})
