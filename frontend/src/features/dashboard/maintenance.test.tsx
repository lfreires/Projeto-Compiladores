import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import maintenance from '../../../../contracts/api/examples/device.maintenance.json'
import faults from '../../../../contracts/api/examples/events.faults.json'
import type { components } from '../../api/schema'
import { CentralCard } from './CentralCard'
import { ZoneCard } from './ZoneCard'
import { EventRow } from '../history/EventRow'

describe('manutenção reportada', () => {
  it.each([
    ['VIGIA', false, false, false],
    ['VIGIA', false, true, true],
    ['ISOLADA', false, true, false],
    ['ISOLADA', false, true, true],
    ['AL_DEG', true, true, false],
    ['AL_DEG', true, false, false],
    ['AL_NORMAL', true, false, true],
    ['CONFIRMA', true, false, false],
  ] as const)('preserva estado %s, al=%s, deg=%s, fault=%s', (state, al, deg, fault) => {
    const zone = { ...maintenance.zones[0], state, al, deg, fault }
    const html = renderToStaticMarkup(<ZoneCard zone={zone} test />)
    expect(html.includes('Em falha')).toBe(fault)
    expect(html.includes('Degradada')).toBe(deg || state === 'AL_DEG')
    expect(html.includes('cobertura reduzida')).toBe(state === 'ISOLADA')
    expect(html.includes('tone-alarm')).toBe(['AL_DEG', 'AL_NORMAL', 'CONFIRMA'].includes(state))
    expect(html).toContain('TESTE')
  })
  it('exibe a flag al mesmo com estado diferente, sem inventar degradação', () => {
    const html = renderToStaticMarkup(
      <ZoneCard zone={{ ...maintenance.zones[0], al: true }} test={false} />,
    )
    expect(html).toContain('Alarme ativo')
    expect(html).not.toContain('Degradada')
  })
  it('avisa modo degradado somente pelo booleano da central, sem deduzir das zonas', () => {
    const html = renderToStaticMarkup(<CentralCard device={maintenance} />)
    expect(html).toContain('Modo degradado: há zona isolada, em falha ou degradada')
    expect(html).toContain('role="status"')
    expect(
      renderToStaticMarkup(<CentralCard device={{ ...maintenance, degraded: false }} />),
    ).not.toContain('Modo degradado')
  })
})

describe('eventos de falha', () => {
  it.each([
    [true, 'zone_fault', 'Falha ativada', 'Falha de zona'],
    [false, 'zone_fault', 'Falha encerrada', 'Falha de zona'],
    [null, 'codigo_futuro', 'Falha', 'codigo_futuro'],
    [undefined, null, 'Falha', 'debug_console'],
  ] as const)(
    'mostra fault_active=%s e código %s nos dois layouts',
    (fault_active, fault_code, label, code) => {
      const event: components['schemas']['EventOut'] = { ...faults[2], fault_active, fault_code }
      for (const mobile of [true, false]) {
        const html = renderToStaticMarkup(<EventRow event={event} mobile={mobile} />)
        expect(html).toContain(label)
        expect(html).toContain(code)
        expect(html).toContain('2')
      }
    },
  )
})
