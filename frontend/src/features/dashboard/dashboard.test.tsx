import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import alarm from '../../../../contracts/api/examples/device.alarm.json'
import offline from '../../../../contracts/api/examples/device.offline_stale.json'
import empty from '../../../../contracts/api/examples/device.never_reported.json'
import { CentralCard } from './CentralCard'
import { ZoneGrid } from './ZoneGrid'
import { IncidentBanner } from './IncidentBanner'
import { EventTable } from '../history/EventTable'

describe('apresentação dos cenários', () => {
  it('mostra alarme confirmado, pendente, isolamento, incidente e marca TESTE', () => {
    const html = renderToStaticMarkup(
      <>
        <CentralCard device={alarm} />
        <ZoneGrid device={alarm} />
        <IncidentBanner incident={alarm.open_incident} />
      </>,
    )
    for (const text of [
      'Alarme confirmado',
      'aguardando confirmação',
      'cobertura reduzida',
      'Modo degradado',
      'TESTE',
      'aria-live="assertive"',
      'Sensores não informados',
    ])
      expect(html).toContain(text)
  })
  it('preserva estado conhecido enquanto avisa offline e desatualização', () => {
    const html = renderToStaticMarkup(<CentralCard device={offline} />)
    for (const text of ['Offline', 'Desatualizado', 'Desarmada', 'Última mensagem'])
      expect(html).toContain(text)
  })
  it('não inventa estado ou zonas antes do primeiro retrato', () => {
    const html = renderToStaticMarkup(
      <>
        <CentralCard device={empty} />
        <ZoneGrid device={empty} />
        <EventTable events={[]} />
      </>,
    )
    for (const text of ['Sem dados', 'Aguardando o primeiro retrato', 'Nenhum evento encontrado'])
      expect(html).toContain(text)
    expect(html).not.toContain('Vigiando')
  })
})
