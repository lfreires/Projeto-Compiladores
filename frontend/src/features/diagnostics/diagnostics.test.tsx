import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import maintenance from '../../../../contracts/api/examples/device.maintenance.json'
import { kilobytes, diagnosticCount, wifiSignal, uptime } from '../../lib/diagnostics'
import { resetReasonLabel } from '../../lib/domain'
import { GatewayMetrics } from './GatewayMetrics'
import { GatewayIdentity } from './GatewayIdentity'

describe('diagnóstico reportado', () => {
  it('formata bytes em kB decimais e preserva zeros', () => {
    expect(kilobytes(176880)).toBe('176,9 kB')
    expect(kilobytes(0)).toBe('0 kB')
    expect(diagnosticCount(0)).toBe('0')
    for (const invalid of [null, undefined, '123', NaN, -1])
      expect(kilobytes(invalid)).toBe('Não informado')
  })
  it.each([
    [-60, 'Bom'],
    [-59, 'Bom'],
    [-61, 'Regular'],
    [-75, 'Regular'],
    [-76, 'Fraco'],
  ])('classifica RSSI %s no limite correto', (rssi, quality) => {
    expect(wifiSignal(rssi)).toBe(`${rssi} dBm · ${quality}`)
  })
  it('formata tempo ligado sem avançar localmente o retrato recebido', () => {
    expect(uptime(4210000)).toBe('1 h 10 min 10 s')
    expect(uptime(0)).toBe('0 s')
    expect(uptime(90061000)).toBe('1 d 1 h 1 min 1 s')
    expect(uptime(null)).toBe('Não informado')
    expect(wifiSignal('forte')).toBe('Não informado')
  })
  it.each([
    ['POWERON', 'Ligação da alimentação'],
    ['TASK_WDT', 'Watchdog de tarefa'],
    ['SOFTWARE', 'Reinicialização por software'],
    ['PANIC', 'Falha crítica'],
    ['INT_WDT', 'Watchdog de interrupção'],
    ['WDT', 'Watchdog'],
    ['BROWNOUT', 'Queda de tensão'],
    ['EXTERNAL', 'Reset externo'],
    ['DEEPSLEEP', 'Retorno do sono profundo'],
    ['SDIO', 'Reset por SDIO'],
    ['UNKNOWN', 'Desconhecido'],
    ['NOVO_RESET', 'NOVO_RESET'],
  ])('apresenta o reset %s', (code, label) => expect(resetReasonLabel(code)).toBe(label))
  it('mostra todos os indicadores e tolera campos ausentes do dicionário diag', () => {
    const html = renderToStaticMarkup(<GatewayMetrics diag={maintenance.diag} />)
    for (const text of [
      'Memória livre',
      '151,2 kB',
      '-71 dBm',
      'Regular',
      'Fila de envio',
      'Descartes da fila',
      'Reconexões MQTT',
      '1 h 10 min 10 s',
      'Horário do diagnóstico',
    ])
      expect(html).toContain(text)
    expect(renderToStaticMarkup(<GatewayMetrics diag={{}} />)).toContain('Não informado')
  })
  it('mostra metadados, valores nulos e reset desconhecido sem quebrar', () => {
    const html = renderToStaticMarkup(
      <GatewayIdentity device={{ ...maintenance, reset_reason: 'FUTURO', boot_id: 0 }} />,
    )
    for (const text of [
      'Firmware',
      '0.1.0',
      'Identificador do boot',
      'FUTURO',
      'Online desde',
      'Última mensagem',
    ])
      expect(html).toContain(text)
    const offline = renderToStaticMarkup(
      <GatewayIdentity
        device={{
          ...maintenance,
          online: false,
          stale: true,
          reset_reason: null,
          last_seen_at: null,
        }}
      />,
    )
    expect(offline).toContain('Offline desde')
    expect(offline).toContain('Desatualizado')
    expect(offline).toContain('Não informado')
  })
})
